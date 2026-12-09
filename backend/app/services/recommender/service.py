"""推荐引擎：热门榜、ItemCF、基于内容、NCF、混合重排，五种方法共用一套数据结构。"""

from __future__ import annotations

import json
import logging
import math
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import jieba
import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize
from sqlalchemy import select

from ...core.config import MODELS_DIR
from ...db import SessionLocal
from ...models import Attraction, City, Rating

log = logging.getLogger(__name__)

CATEGORIES = ["自然风光", "历史古迹", "古镇古村", "宗教文化", "博物馆与展馆", "主题乐园", "城市地标", "休闲公园", "民俗体验", "红色旅游"]
CAT_INDEX = {c: i for i, c in enumerate(CATEGORIES)}
ALGORITHMS = ["popular", "itemcf", "content", "ncf", "hybrid"]
ALGORITHM_LABELS = {"popular": "热门榜", "itemcf": "ItemCF", "content": "基于内容", "ncf": "NCF", "hybrid": "混合重排"}
TAU_KM = 100.0
ALPHA_TYPE = 0.6  # 内容匹配里“类型路”的权重，文本路占 1 - ALPHA_TYPE
# 混合重排权重：在真实数据（6,761 景点 / 41k 评分，每个景点约 6 条评分）上用留一法比较了 5 组权重，
# 样例库上的 ncf 0.45 / itemcf 0.25 在稀疏评分下不如内容与类型匹配，因此改为下面的组合（带位置时 hit@10 0.038，最高）。
# 有位置时整体再乘以距离因子 (0.5 + 0.5·exp(-d/100km))。
WEIGHTS = {"ncf": 0.10, "itemcf": 0.20, "content": 0.20, "type": 0.20, "popularity": 0.20, "season": 0.10}


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lng2 - lng1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _minmax(x) -> np.ndarray:
    x = np.asarray(x, dtype=np.float32)
    lo, hi = float(x.min()), float(x.max())
    return (x - lo) / (hi - lo) if hi > lo else np.zeros_like(x)


def _jieba_tokens(text: str) -> list[str]:
    return [t for t in jieba.lcut(text or "") if t.strip()]


@dataclass
class Item:
    id: int
    name: str
    category: str
    tags: list
    city_id: int
    city: str
    lat: float
    lng: float
    avg_rating: float
    rating_count: int
    popularity: float
    description: str
    image_url: str
    seasons: list
    ticket_price: float


@dataclass
class RecInput:
    user_id: int | None = None
    algorithm: str = "hybrid"
    k: int = 10
    lat: float | None = None
    lng: float | None = None
    city_id: int | None = None
    explicit_categories: list = field(default_factory=list)
    include_rated: bool = False


class Recommender:
    def __init__(self) -> None:
        self.loaded = False
        self.items: list[Item] = []
        self.item_pos: dict[int, int] = {}
        self.categories: list[str] = []
        self.user_ids: list[int] = []
        self.user_pos: dict[int, int] = {}
        self.city_coords: dict[int, tuple[float, float, str]] = {}
        self.ncf = None
        self.ncf_meta: dict = {}
        self.ncf_user_pos: dict[int, int] = {}

    # ------------------------------------------------------------------ 加载
    def load(self) -> None:
        with SessionLocal() as db:
            rows = db.scalars(select(Attraction).where(Attraction.in_pool.is_(True))).all()
            cities = {c.id: c for c in db.scalars(select(City)).all()}
            ratings = db.scalars(select(Rating)).all()

        self.items = [
            Item(
                id=a.id,
                name=a.name,
                category=a.category,
                tags=list(a.tags or []),
                city_id=a.city_id,
                city=cities[a.city_id].name if a.city_id in cities else "",
                lat=a.lat,
                lng=a.lng,
                avg_rating=a.avg_rating,
                rating_count=a.rating_count,
                popularity=a.popularity,
                description=a.description or "",
                image_url=a.image_url or "",
                seasons=list(a.suggested_seasons or []),
                ticket_price=a.ticket_price,
            )
            for a in rows
        ]
        self.item_pos = {it.id: i for i, it in enumerate(self.items)}
        self.categories = [it.category for it in self.items]
        self.city_coords = {cid: (c.lat, c.lng, c.name) for cid, c in cities.items()}
        n = len(self.items)
        if n == 0:
            log.warning("no attractions in pool")
            self.loaded = True
            return

        # 内容向量：类型 one-hot(3) + 标签 TF-IDF(2)；介绍文本单独一路
        type_rows, type_cols, type_vals = [], [], []
        tag_docs, text_docs = [], []
        for i, it in enumerate(self.items):
            type_rows.append(i)
            type_cols.append(CAT_INDEX.get(it.category, 0))
            type_vals.append(3.0)
            tag_docs.append(" ".join(it.tags) if it.tags else it.category)
            text_docs.append(it.description or it.name)
        tag_tfidf = TfidfVectorizer(token_pattern=r"(?u)\b[\w\u4e00-\u9fff]+\b").fit_transform(tag_docs) * 2.0
        type_mat = sparse.csr_matrix((type_vals, (type_rows, type_cols)), shape=(n, len(CATEGORIES)))
        self.C_type = normalize(sparse.hstack([type_mat, tag_tfidf]).tocsr(), norm="l2", axis=1)
        text_vec = TfidfVectorizer(tokenizer=_jieba_tokens, token_pattern=None, lowercase=False, max_features=50000)
        self.C_text = normalize(text_vec.fit_transform(text_docs), norm="l2", axis=1)

        # 评分矩阵（用户 × 景点），去掉景点均值用于 ItemCF
        user_ids = sorted({r.user_id for r in ratings if r.attraction_id in self.item_pos})
        self.user_ids = user_ids
        self.user_pos = {u: i for i, u in enumerate(user_ids)}
        rows_i, cols_i, vals = [], [], []
        for r in ratings:
            if r.attraction_id in self.item_pos and r.user_id in self.user_pos:
                rows_i.append(self.user_pos[r.user_id])
                cols_i.append(self.item_pos[r.attraction_id])
                vals.append(float(r.score))
        self.R = sparse.csr_matrix((vals, (rows_i, cols_i)), shape=(len(user_ids), n))
        self._rebuild_centered()

        self.popularity = _minmax([math.log1p(it.rating_count) for it in self.items])
        self.rating_norm = np.array([it.avg_rating / 5.0 for it in self.items], dtype=np.float32)
        self.seasons = np.array([[m in it.seasons for m in range(1, 13)] for it in self.items], dtype=bool)

        self._load_ncf()
        self.loaded = True
        log.info("recommender loaded: %d items, %d users, %d ratings", n, len(user_ids), len(vals))

    @staticmethod
    def _center_by_item(R: sparse.csr_matrix) -> sparse.csr_matrix:
        coo = R.tocoo()
        counts = np.bincount(coo.col, minlength=R.shape[1])
        sums = np.bincount(coo.col, weights=coo.data, minlength=R.shape[1])
        means = sums / np.maximum(counts, 1)
        return sparse.csr_matrix((coo.data - means[coo.col], (coo.row, coo.col)), shape=R.shape)

    def _load_ncf(self) -> None:
        try:
            import torch

            from ...ml.ncf import NCF

            meta_path, weights_path = MODELS_DIR / "ncf_meta.json", MODELS_DIR / "ncf.pt"
            if not (meta_path.exists() and weights_path.exists()):
                return
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if meta.get("item_ids") != [it.id for it in self.items]:
                log.warning("ncf meta does not match current item pool, skipping ncf")
                return
            meta_users = list(meta.get("user_ids") or [])
            # 训练后新注册的用户可以不在索引里（对他们单独回退）；但训练过的用户不能消失
            if not set(meta_users) <= set(self.user_ids):
                log.warning("ncf trained users missing from current pool, ncf disabled")
                return
            model = NCF(len(meta_users), len(self.items))
            state = torch.load(weights_path, map_location="cpu")
            model.load_state_dict(state)
            model.eval()
            self.ncf = model
            self.ncf_meta = meta
            self.ncf_user_pos = {u: i for i, u in enumerate(meta_users)}
            log.info("ncf model loaded (%d users, %d items)", len(meta_users), len(self.items))
        except Exception as exc:  # torch 未安装或模型文件损坏时，NCF 自动降级
            log.info("ncf unavailable: %s", exc)

    # ------------------------------------------------------------------ 各路打分
    def rated(self, user_id: int | None) -> list[tuple[int, float]]:
        if user_id is None or user_id not in self.user_pos:
            return []
        row = self.R.getrow(self.user_pos[user_id])
        return [(int(c), float(v)) for c, v in zip(row.indices, row.data)]

    def _rebuild_centered(self) -> None:
        self.Rc = self._center_by_item(self.R)
        self.Rc_csc = self.Rc.tocsc()
        self.RcT = self.Rc.T.tocsr()
        self.Rc_norms = np.sqrt(np.asarray(self.Rc.multiply(self.Rc).sum(axis=0)).ravel()) + 1e-9
        self._rebuild_implicit()

    def _rebuild_implicit(self) -> None:
        """景点 × 景点的“共喜”余弦相似度：基于 4 分及以上的评分，样本少时打折。"""
        liked = self.R.copy()
        liked.data = (liked.data >= 4).astype(np.float32)
        liked = liked.tocsr()
        Lt = normalize(liked.T.tocsr(), norm="l2", axis=1)
        S = (Lt @ Lt.T).tocsr().astype(np.float32)  # 保持稀疏：候选池上万时也不会撑爆内存
        S.setdiag(0.0)
        S.data[S.data < 0.05] = 0.0
        S.eliminate_zeros()
        self.S_item = S

    def apply_rating(self, user_id: int, attraction_id: int, score: float) -> None:
        """用户在前端评分后，立即更新内存里的评分矩阵，让下一次推荐反映新行为。"""
        if not self.loaded or attraction_id not in self.item_pos:
            return
        item_idx = self.item_pos[attraction_id]
        if user_id not in self.user_pos:
            coo = self.R.tocoo()
            self.user_ids.append(user_id)
            self.user_pos[user_id] = len(self.user_ids) - 1
            data = np.append(coo.data, float(score))
            rows = np.append(coo.row, self.user_pos[user_id])
            cols = np.append(coo.col, item_idx)
            self.R = sparse.csr_matrix((data, (rows, cols)), shape=(len(self.user_ids), len(self.items)))
        else:
            self.R[self.user_pos[user_id], item_idx] = score
        self._rebuild_centered()

    def popular_scores(self) -> np.ndarray:
        return 0.6 * self.popularity + 0.4 * self.rating_norm

    def itemcf_scores(self, user_id: int | None) -> np.ndarray | None:
        """隐式 ItemCF：喜欢（≥4 分）的景点各自贡献“共喜相似度”，按评分加权求和。"""
        rated = self.rated(user_id)
        if not rated:
            return None
        n = len(self.items)
        w = np.zeros(n, dtype=np.float32)
        liked_any = False
        for j, r in rated:
            if r >= 4:
                w[j] = min(1.0, 0.5 + (r - 4) * 0.5)  # 4 分 → 0.5，5 分 → 1.0
                liked_any = True
        if not liked_any:  # 没有高分：退化为按相对评分（可正可负）加权
            for j, r in rated:
                w[j] = (r - 3.0) / 2.0
        score = np.asarray(self.S_item @ w).ravel().astype(np.float32)
        score[[j for j, _ in rated]] = 0.0
        score[score < 0] = 0.0
        if not score.any():
            return None
        return _minmax(score)

    def content_vectors(self, user_id: int | None, explicit_categories: list[str] | None = None) -> tuple[np.ndarray, np.ndarray]:
        """返回 (用户类型向量, 用户文本向量)，都已 L2 归一化。"""
        rated = self.rated(user_id)
        if rated:
            cols = np.array([c for c, _ in rated])
            w = np.array([(r - 3.0) / 2.0 for _, r in rated], dtype=np.float32)
            type_vec = np.asarray(self.C_type[cols].multiply(w[:, None]).sum(axis=0)).ravel() / (np.abs(w).sum() + 1e-9)
            pos = np.clip(w, 0, None)
            text_vec = np.asarray(self.C_text[cols].multiply(pos[:, None]).sum(axis=0)).ravel() / (pos.sum() + 1e-9)
        else:
            type_vec = np.zeros(self.C_type.shape[1], dtype=np.float32)
            text_vec = np.zeros(self.C_text.shape[1], dtype=np.float32)
        if explicit_categories:
            cats = [CAT_INDEX[c] for c in explicit_categories if c in CAT_INDEX]
            if cats:
                prior = np.zeros(self.C_type.shape[1], dtype=np.float32)
                for c in cats:
                    prior[c] = 3.0 / len(cats)
                prior /= np.linalg.norm(prior) + 1e-9
                if rated:
                    type_vec = type_vec / (np.linalg.norm(type_vec) + 1e-9)
                    type_vec = 0.5 * type_vec + 0.5 * prior
        type_vec = type_vec / (np.linalg.norm(type_vec) + 1e-9)
        text_vec = text_vec / (np.linalg.norm(text_vec) + 1e-9)
        return type_vec.astype(np.float32), text_vec.astype(np.float32)

    def content_scores(self, user_id: int | None, explicit_categories: list[str] | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        type_vec, text_vec = self.content_vectors(user_id, explicit_categories)
        type_score = np.asarray(self.C_type @ type_vec).ravel()
        text_score = np.asarray(self.C_text @ text_vec).ravel()
        return (ALPHA_TYPE * type_score + (1 - ALPHA_TYPE) * text_score).astype(np.float32), type_score.astype(np.float32), text_score.astype(np.float32)

    def ncf_scores(self, user_id: int | None) -> np.ndarray | None:
        if self.ncf is None or user_id is None:
            return None
        idx = self.ncf_user_pos.get(user_id)
        if idx is None:  # 训练之后才注册的用户：没有嵌入，回退到其他算法
            return None
        try:
            return self.ncf.predict_all(idx)
        except Exception as exc:
            log.warning("ncf predict failed: %s", exc)
            return None

    def distance_scores(self, lat: float | None, lng: float | None) -> tuple[np.ndarray, np.ndarray]:
        n = len(self.items)
        dist = np.full(n, np.nan, dtype=np.float32)
        if lat is None or lng is None:
            return np.zeros(n, dtype=np.float32), dist
        for i, it in enumerate(self.items):
            dist[i] = haversine_km(lat, lng, it.lat, it.lng)
        return np.exp(-dist / TAU_KM).astype(np.float32), dist

    def season_scores(self, month: int | None = None) -> np.ndarray:
        m = month or datetime.now().month
        return self.seasons[:, m - 1].astype(np.float32) if self.seasons.size else np.zeros(len(self.items), dtype=np.float32)

    # ------------------------------------------------------------------ 主流程
    def recommend(self, req: RecInput) -> list[dict]:
        if not self.loaded or not self.items:
            return []
        n = len(self.items)
        rated = self.rated(req.user_id)
        rated_mask = np.zeros(n, dtype=bool)
        if rated and not req.include_rated:
            rated_mask[[c for c, _ in rated]] = True

        lat, lng = req.lat, req.lng
        if (lat is None or lng is None) and req.city_id in self.city_coords:
            lat, lng = self.city_coords[req.city_id][:2]
        G, dist = self.distance_scores(lat, lng)
        S = self.season_scores()
        P = self.popularity
        C, C_type, C_text = self.content_scores(req.user_id, req.explicit_categories)
        I = self.itemcf_scores(req.user_id)
        N = self.ncf_scores(req.user_id)
        has_location = lat is not None and lng is not None

        fallback_note = None
        if req.algorithm == "popular":
            total = self.popular_scores()
        elif req.algorithm == "itemcf":
            if I is None:
                total, fallback_note = self.popular_scores(), "还没有评分记录，暂用热门榜代替"
            else:
                total = I
        elif req.algorithm == "content":
            total = C
        elif req.algorithm == "ncf":
            if N is None:
                total, fallback_note = C, "NCF 模型未加载或用户无评分，暂用基于内容代替"
            else:
                total = _minmax(N)
        else:
            parts = {"content": C, "type": _minmax(C_type), "popularity": P, "season": S}
            if N is not None:
                parts["ncf"] = _minmax(N)
            if I is not None:
                parts["itemcf"] = I
            weights = {k: WEIGHTS[k] for k in parts}
            wsum = sum(weights.values())
            total = sum(weights[k] * parts[k] for k in parts) / wsum
            if has_location:
                # 距离作为重排因子：1000 公里外的景点最多只剩一半分，附近几乎不衰减
                total = total * (0.5 + 0.5 * G)

        candidate = ~rated_mask
        order = np.argsort(-np.where(candidate, total, -np.inf))
        # 候选窗口要足够大：同类型景点分数常常并列，窗口太小会导致多样性规则把结果砍光
        picked = self._diversify(order[: max(req.k * 25, 300)], req.k)
        liked_names = [self.items[c].name for c, _ in sorted(rated, key=lambda x: -x[1])[:3]]
        results = []
        for rank, i in enumerate(picked):
            it = self.items[i]
            results.append(
                {
                    "attraction_id": it.id,
                    "name": it.name,
                    "category": it.category,
                    "tags": it.tags,
                    "city": it.city,
                    "city_id": it.city_id,
                    "image_url": it.image_url,
                    "avg_rating": it.avg_rating,
                    "rating_count": it.rating_count,
                    "ticket_price": it.ticket_price,
                    "suggested_duration": "",
                    "score": float(total[i]),
                    "distance_km": None if not has_location or not np.isfinite(dist[i]) else round(float(dist[i]), 1),
                    "scores": {
                        "ncf": None if N is None else round(float(_minmax(N)[i]), 3),
                        "itemcf": None if I is None else round(float(I[i]), 3),
                        "content": round(float(C[i]), 3),
                        "type_match": round(float(C_type[i]), 3),
                        "text_match": round(float(C_text[i]), 3),
                        "popularity": round(float(P[i]), 3),
                        "distance": round(float(G[i]), 3) if has_location else None,
                        "season": round(float(S[i]), 3),
                    },
                    "liked_names": liked_names,
                }
            )
        if fallback_note:
            for r in results:
                r["fallback_note"] = fallback_note
        return results

    def _diversify(self, order: np.ndarray, k: int, max_run: int = 2) -> list[int]:
        """同一类型最多连续出现 max_run 个；若候选窗口里全是同一类型，再从完整排序里补足 k 个。"""
        picked: list[int] = self._pick_diverse(order[: max(k * 25, 300)], k, max_run)
        if len(picked) < k:
            chosen = set(picked)
            for i in order.tolist():
                if i not in chosen:
                    picked.append(i)
                    chosen.add(i)
                    if len(picked) >= k:
                        break
        return picked

    def _pick_diverse(self, order: np.ndarray, k: int, max_run: int) -> list[int]:
        picked: list[int] = []
        run_cat, run_len = None, 0
        for i in order.tolist():
            cat = self.categories[i]
            if run_len >= max_run and cat == run_cat:
                continue
            picked.append(i)
            run_len = run_len + 1 if cat == run_cat else 1
            run_cat = cat
            if len(picked) >= k:
                break
        return picked


recommender = Recommender()
