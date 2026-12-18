"""MovieLens 100K 在线影片推荐（“算法对比”页切换到 MovieLens 数据集时使用）。

做法：把系统用户的旅行画像（10 类偏好）按映射表“翻译”成电影题材口味（19 个题材），
在 943 位 MovieLens 观众里按题材口味余弦相似度找最像的一位（“观影分身”，同龄、同性别只做小幅加权），
再用与 ml/evaluate_movielens.py 完全一致的五种算法为他出片单：
    热门榜 / ItemCF / 基于内容 / NCF / 混合重排
用户也可以在前端点选题材微调口味，系统会重新匹配观影分身并重算五列结果。

数据：data/raw/movielens/（u.data、u.item、u.user、u.genre）
模型：models/ncf_movielens.pt + ncf_movielens_meta.json（ml/train_ncf_movielens.py 训练）
"""

from __future__ import annotations

import json
import logging
import threading

import numpy as np
from scipy import sparse
from sklearn.preprocessing import normalize

from ..core.config import DATA_DIR, MODELS_DIR
from .recommender.service import ALGORITHMS, ALGORITHM_LABELS

log = logging.getLogger(__name__)

ML_DIR = DATA_DIR / "raw" / "movielens"

GENRE_ZH = {
    "unknown": "未分类",
    "Action": "动作",
    "Adventure": "冒险",
    "Animation": "动画",
    "Children's": "儿童",
    "Comedy": "喜剧",
    "Crime": "犯罪",
    "Documentary": "纪录",
    "Drama": "剧情",
    "Fantasy": "奇幻",
    "Film-Noir": "黑色电影",
    "Horror": "恐怖",
    "Musical": "歌舞",
    "Mystery": "悬疑",
    "Romance": "爱情",
    "Sci-Fi": "科幻",
    "Thriller": "惊悚",
    "War": "战争",
    "Western": "西部",
}

OCCUPATION_ZH = {
    "other": "其他",
    "academic/educator": "教育/科研",
    "artist": "艺术家",
    "clerical/admin": "文员/行政",
    "college/grad student": "大学生/研究生",
    "customer service": "客服",
    "doctor/health care": "医生/医疗",
    "executive/managerial": "管理者",
    "farmer": "农民",
    "homemaker": "全职家务",
    "K-12 student": "中小学生",
    "lawyer": "律师",
    "programmer": "程序员",
    "retired": "退休",
    "sales/marketing": "销售/市场",
    "scientist": "科研人员",
    "self-employed": "自由职业",
    "technician/engineer": "技术员/工程师",
    "tradesman/craftsman": "工匠/手艺人",
    "unemployed": "待业",
    "writer": "作家",
}

# 旅行偏好（10 类）→ 电影题材（19 类）的映射权重：把系统用户画像“翻译”成电影口味
CATEGORY_TO_GENRES = {
    "自然风光": {"Adventure": 0.9, "Documentary": 0.5, "Drama": 0.25, "Western": 0.15},
    "历史古迹": {"War": 0.5, "Western": 0.5, "Documentary": 0.5, "Drama": 0.45, "Film-Noir": 0.2},
    "古镇古村": {"Drama": 0.7, "Romance": 0.55, "Comedy": 0.25, "Musical": 0.2},
    "宗教文化": {"Documentary": 0.6, "Drama": 0.5, "Fantasy": 0.3, "Mystery": 0.2},
    "博物馆与展馆": {"Documentary": 0.75, "Mystery": 0.4, "Drama": 0.35, "Film-Noir": 0.2},
    "主题乐园": {"Children's": 0.9, "Animation": 0.8, "Comedy": 0.55, "Fantasy": 0.45, "Adventure": 0.3},
    "城市地标": {"Action": 0.5, "Thriller": 0.45, "Drama": 0.35, "Crime": 0.3, "Comedy": 0.2},
    "休闲公园": {"Comedy": 0.6, "Romance": 0.45, "Children's": 0.25, "Musical": 0.2},
    "民俗体验": {"Comedy": 0.45, "Musical": 0.4, "Romance": 0.35, "Drama": 0.3},
    "红色旅游": {"War": 0.9, "Documentary": 0.55, "Drama": 0.35},
}

# 与 ml/evaluate_movielens.py 一致的混合权重：电影数据没有季节与地理位置，内容两路合并为题材一路
WEIGHTS = {"ncf": 0.10, "itemcf": 0.20, "content": 0.40, "popularity": 0.20}
AGE_RANGE = {"18-24": (18, 24), "25-34": (25, 34), "35-44": (35, 44), "45-54": (45, 54), "55+": (55, 120)}
GENRE_OPTIONS = [
    "Action", "Adventure", "Animation", "Children's", "Comedy", "Crime", "Documentary", "Drama",
    "Fantasy", "Film-Noir", "Horror", "Musical", "Mystery", "Romance", "Sci-Fi", "Thriller", "War", "Western",
]


def _minmax(x) -> np.ndarray:
    x = np.asarray(x, dtype=np.float32)
    lo, hi = float(x.min()), float(x.max())
    return (x - lo) / (hi - lo) if hi > lo else np.zeros_like(x)


class MovieLensRecommender:
    def __init__(self) -> None:
        self.loaded = False
        self.available = False
        self.note = ""
        self._lock = threading.Lock()
        self.genre_keys: list[str] = []
        self.genre_pos: dict[str, int] = {}
        self.n_genres = 0
        self.user_ids: list[int] = []
        self.item_ids: list[int] = []
        self.user_pos: dict[int, int] = {}
        self.item_pos: dict[int, int] = {}
        self.titles: list[str] = []
        self.years: list[int | None] = []
        self.genre_lists: list[list[str]] = []
        self.users: dict[int, dict] = {}
        self.ages: np.ndarray | None = None
        self.genders: np.ndarray | None = None
        self.ncf = None
        self.ncf_val_rmse: float | None = None

    # ------------------------------------------------------------------ 加载
    def ensure_loaded(self) -> bool:
        if not self.loaded:
            with self._lock:
                if not self.loaded:
                    try:
                        self._load()
                        self.available = True
                    except Exception as exc:  # 数据或模型缺失时，接口返回可读的提示
                        log.warning("movielens unavailable: %s", exc)
                        self.available = False
                        self.note = str(exc)
                    self.loaded = True
        return self.available

    def _load(self) -> None:
        root = ML_DIR
        need = ["u.data", "u.item", "u.user", "u.genre"]
        missing = [f for f in need if not (root / f).exists()]
        if missing:
            raise FileNotFoundError(f"data/raw/movielens 缺少 {', '.join(missing)}")

        # 题材顺序（19 个）
        pairs = []
        for line in (root / "u.genre").read_text(encoding="latin-1").splitlines():
            if "|" in line:
                name, idx = line.rsplit("|", 1)
                pairs.append((int(idx), name.strip()))
        pairs.sort()
        self.genre_keys = [n for _, n in pairs]
        self.n_genres = len(self.genre_keys)
        self.genre_pos = {k: i for i, k in enumerate(self.genre_keys)}

        # 电影：片名、年份、题材标记
        movie: dict[int, tuple[str, int | None, list[int]]] = {}
        for line in (root / "u.item").read_text(encoding="latin-1").splitlines():
            if not line.strip():
                continue
            parts = line.split("|")
            mid = int(parts[0])
            raw_title = parts[1]
            title, year = raw_title, None
            if raw_title.endswith(")") and "(" in raw_title:
                base, _, tail = raw_title.rpartition("(")
                y = tail[:-1]
                if y.isdigit() and len(y) == 4:
                    title, year = base.strip(), int(y)
            flags = [int(float(x)) for x in parts[5:24]]
            movie[mid] = (title, year, flags)

        # 评分矩阵
        users, items, rows, cols, vals = set(), set(), [], [], []
        for line in (root / "u.data").read_text(encoding="latin-1").splitlines():
            if not line.strip():
                continue
            u, i, r, _ts = line.split("\t")
            u, i, r = int(u), int(i), float(r)
            users.add(u)
            items.add(i)
            rows.append(u)
            cols.append(i)
            vals.append(r)
        self.user_ids = sorted(users)
        self.item_ids = sorted(items)
        self.user_pos = {u: k for k, u in enumerate(self.user_ids)}
        self.item_pos = {i: k for k, i in enumerate(self.item_ids)}
        n_users, n_items = len(self.user_ids), len(self.item_ids)
        self.R = sparse.csr_matrix(
            (np.asarray(vals, dtype=np.float32), (np.asarray([self.user_pos[r] for r in rows]), np.asarray([self.item_pos[c] for c in cols]))),
            shape=(n_users, n_items),
        )

        G = np.zeros((n_items, self.n_genres), dtype=np.float32)
        self.titles, self.years, self.genre_lists = [], [], []
        for pos, mid in enumerate(self.item_ids):
            t, y, flags = movie[mid]
            G[pos] = flags
            self.titles.append(t)
            self.years.append(y)
            self.genre_lists.append([self.genre_keys[k] for k, f in enumerate(flags) if f])
        self.C_type = normalize(sparse.csr_matrix(G), norm="l2", axis=1).tocsr()

        # 统计与热门榜
        self.cnt = np.asarray(self.R.getnnz(axis=0)).ravel().astype(np.float32)
        self.avg = np.asarray(self.R.sum(axis=0)).ravel() / np.maximum(self.cnt, 1)
        self.popularity = (0.6 * _minmax(np.log1p(self.cnt)) + 0.4 * (self.avg / 5.0)).astype(np.float32)

        # 隐式 ItemCF：喜欢（≥4 分）的“共喜余弦”，阈值 0.05，与离线评估一致
        liked = self.R.copy()
        liked.data = (liked.data >= 4).astype(np.float32)
        Lt = normalize(liked.T.tocsr(), norm="l2", axis=1)
        S = (Lt @ Lt.T).tocsr().astype(np.float32)
        S.setdiag(0.0)
        S.data[S.data < 0.05] = 0.0
        S.eliminate_zeros()
        self.S_item = S

        # 观众人口统计信息
        self.users = {}
        for line in (root / "u.user").read_text(encoding="latin-1").splitlines():
            if not line.strip():
                continue
            uid, age, gender, occ, _zip = line.split("|")
            self.users[int(uid)] = {"age": int(age), "gender": gender, "occupation": occ}
        self.ages = np.array([self.users[u]["age"] for u in self.user_ids], dtype=np.float32)
        self.genders = np.array([self.users[u]["gender"] for u in self.user_ids])

        # 每位观众的题材口味向量：高分（>3）为正、低分为负，按 (r-3)/2 加权后 L2 归一化
        W = self.R.copy()
        W.data = ((W.data - 3.0) / 2.0).astype(np.float32)
        taste = normalize(np.asarray(W @ self.C_type.toarray()))
        self.user_taste = taste.astype(np.float32)
        mean_taste = self.user_taste.mean(axis=0)
        self.avg_taste = (mean_taste / (np.linalg.norm(mean_taste) + 1e-9)).astype(np.float32)

        self._load_ncf(n_users, n_items)
        log.info("movielens loaded: %d users, %d movies, %d ratings, ncf=%s", n_users, n_items, self.R.nnz, self.ncf is not None)

    def _load_ncf(self, n_users: int, n_items: int) -> None:
        meta_path, weights_path = MODELS_DIR / "ncf_movielens_meta.json", MODELS_DIR / "ncf_movielens.pt"
        if not (meta_path.exists() and weights_path.exists()):
            log.info("ncf_movielens model not found, fallback to content for NCF column")
            return
        try:
            import torch

            from ..ml.ncf import NCF

            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if meta.get("user_ids") != [int(u) for u in self.user_ids] or meta.get("movie_ids") != [int(i) for i in self.item_ids]:
                log.warning("ncf_movielens meta does not match data, skipping ncf")
                return
            model = NCF(n_users, n_items)
            model.load_state_dict(torch.load(weights_path, map_location="cpu"))
            model.eval()
            self.ncf = model
            self.ncf_val_rmse = meta.get("val_rmse")
        except Exception as exc:
            log.info("ncf_movielens unavailable: %s", exc)
            self.ncf = None

    # ------------------------------------------------------------------ 画像 → 电影口味
    def profile_taste(self, preference: dict) -> np.ndarray:
        """把系统用户的旅行偏好向量（10 类）翻译成 19 维电影题材口味向量。"""
        vec = np.zeros(self.n_genres, dtype=np.float32)
        for cat, val in (preference or {}).items():
            v = float(val)
            if v <= 0:
                continue
            for g, w in CATEGORY_TO_GENRES.get(cat, {}).items():
                j = self.genre_pos.get(g)
                if j is not None:
                    vec[j] += v * w
        norm = float(np.linalg.norm(vec))
        if norm < 1e-9:
            return self.avg_taste.copy()
        return (vec / norm).astype(np.float32)

    def taste_from_genres(self, genres: list[str]) -> np.ndarray | None:
        """用户在“微调口味”里点选的题材 → 等权题材向量；空则返回 None（按画像映射）。"""
        vec = np.zeros(self.n_genres, dtype=np.float32)
        for g in genres or []:
            j = self.genre_pos.get(g)
            if j is not None and self.genre_keys[j] != "unknown":
                vec[j] = 1.0
        norm = float(np.linalg.norm(vec))
        return (vec / norm).astype(np.float32) if norm > 0 else None

    def _top_genre_keys(self, vec: np.ndarray, n: int = 3) -> list[str]:
        order = np.argsort(-vec)[:n]
        return [self.genre_keys[i] for i in order if vec[i] > 1e-6]

    def _top_genres_zh(self, vec: np.ndarray, n: int = 3) -> list[str]:
        order = np.argsort(-vec)[:n]
        return [GENRE_ZH.get(self.genre_keys[i], self.genre_keys[i]) for i in order if vec[i] > 1e-6]

    def match_twin(self, target: np.ndarray, age_band: str, gender: str | None) -> tuple[int, float]:
        """按题材口味余弦相似度找最像的 MovieLens 观众；同龄 +0.04、同性别 +0.02 只作小幅加权。"""
        sims = self.user_taste @ target
        bonus = np.zeros(len(self.user_ids), dtype=np.float32)
        band = AGE_RANGE.get(age_band or "")
        if band:
            bonus += ((self.ages >= band[0]) & (self.ages <= band[1])).astype(np.float32) * 0.04
        g = {"男": "M", "女": "F"}.get(gender or "", gender or "")
        if g in ("M", "F"):
            bonus += (self.genders == g).astype(np.float32) * 0.02
        best = int(np.argmax(sims + bonus))
        return best, float(sims[best])

    # ------------------------------------------------------------------ 五种算法打分
    def _user_scores(self, u_idx: int) -> tuple[dict[str, np.ndarray | None], np.ndarray]:
        row = self.R.getrow(u_idx)
        rated_cols = row.indices.tolist()
        rated_vals = row.data.tolist()
        n_items = len(self.item_ids)
        mask = np.ones(n_items, dtype=bool)
        mask[rated_cols] = False

        # 基于内容：按 (r-3)/2 加权平均用户题材画像
        w = np.array([(r - 3.0) / 2.0 for r in rated_vals], dtype=np.float32)
        if rated_cols:
            type_vec = np.asarray(self.C_type[rated_cols].multiply(w[:, None]).sum(axis=0)).ravel() / (np.abs(w).sum() + 1e-9)
            type_vec = type_vec / (np.linalg.norm(type_vec) + 1e-9)
        else:
            type_vec = np.zeros(self.n_genres, dtype=np.float32)
        content = np.asarray(self.C_type @ type_vec).ravel().astype(np.float32)

        # 隐式 ItemCF
        iw = np.zeros(n_items, dtype=np.float32)
        if any(r >= 4 for r in rated_vals):
            for j, r in zip(rated_cols, rated_vals):
                if r >= 4:
                    iw[j] = min(1.0, 0.5 + (r - 4) * 0.5)
        else:
            for j, r in zip(rated_cols, rated_vals):
                iw[j] = (r - 3.0) / 2.0
        icf_raw = np.asarray(self.S_item @ iw).ravel().astype(np.float32)
        icf_raw[rated_cols] = 0.0
        icf_raw[icf_raw < 0] = 0.0
        itemcf = _minmax(icf_raw) if icf_raw.any() else self.popularity

        # NCF
        ncf = None
        if self.ncf is not None:
            try:
                ncf = _minmax(self.ncf.predict_all(u_idx))
            except Exception as exc:
                log.warning("movielens ncf predict failed: %s", exc)

        # 混合重排
        parts = {"content": content, "popularity": self.popularity, "itemcf": itemcf}
        if ncf is not None:
            parts["ncf"] = ncf
        wsum = sum(WEIGHTS[k] for k in parts)
        hybrid = (sum(WEIGHTS[k] * parts[k] for k in parts) / wsum).astype(np.float32)

        scores: dict[str, np.ndarray | None] = {"popular": self.popularity, "itemcf": itemcf, "content": content, "ncf": ncf, "hybrid": hybrid}
        return scores, mask

    # ------------------------------------------------------------------ 对比输出
    def compare(self, preference: dict, age_band: str, gender: str | None, genres: list[str] | None = None, k: int = 8) -> dict:
        profile_vec = self.profile_taste(preference)
        mapped_keys = self._top_genre_keys(profile_vec, 3)
        picked = self.taste_from_genres(genres or [])
        target = picked if picked is not None else profile_vec

        u_idx, sim = self.match_twin(target, age_band, gender)
        uid = self.user_ids[u_idx]
        info = self.users.get(uid, {})
        scores, mask = self._user_scores(u_idx)

        columns = []
        for algo in ALGORITHMS:
            s = scores.get(algo)
            fallback = None
            if s is None:  # NCF 模型未加载时回退到基于内容
                s = scores["content"]
                fallback = "NCF 模型未加载，暂用基于内容代替"
            order = np.argsort(-np.where(mask, s, -np.inf))[:k]
            items = []
            for i in order.tolist():
                gzh = [GENRE_ZH.get(g, g) for g in self.genre_lists[i] if g != "unknown"] or ["未分类"]
                items.append(
                    {
                        "movie_id": int(self.item_ids[i]),
                        "title": self.titles[i],
                        "year": self.years[i],
                        "genres": gzh,
                        "avg_rating": round(float(self.avg[i]), 2),
                        "rating_count": int(self.cnt[i]),
                        "score": round(float(s[i]), 4),
                    }
                )
            col = {"algorithm": algo, "label": ALGORITHM_LABELS[algo], "items": items}
            if fallback:
                col["fallback_note"] = fallback
            columns.append(col)

        twin_taste = self.user_taste[u_idx]
        top_target = self._top_genre_keys(target, 5)
        top_twin = self._top_genre_keys(twin_taste, 5)
        shared = [GENRE_ZH.get(g, g) for g in top_target if g in top_twin]

        return {
            "twin": {
                "ml_user_id": int(uid),
                "age": info.get("age"),
                "gender": {"M": "男", "F": "女"}.get(info.get("gender", ""), info.get("gender", "")),
                "occupation": OCCUPATION_ZH.get(info.get("occupation", ""), info.get("occupation", "")),
                "n_ratings": int(self.R.getrow(u_idx).nnz),
                "match": round(sim, 3),
                "top_genres": self._top_genres_zh(twin_taste, 3),
                "shared_genres": shared[:3],
            },
            "mapped_genres": self._top_genres_zh(profile_vec, 4),
            "default_genres": mapped_keys,
            "genre_options": [{"key": g, "label": GENRE_ZH.get(g, g)} for g in GENRE_OPTIONS if g in self.genre_pos],
            "columns": columns,
        }


movie_recommender = MovieLensRecommender()