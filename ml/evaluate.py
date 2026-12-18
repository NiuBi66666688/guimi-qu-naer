"""离线评估：留一法（每个用户留出一条高分评分），比较五种方法。

用法（在 backend 目录下）：
    .venv\\Scripts\\python.exe ..\\ml\\evaluate.py --epochs 30

输出 experiments/metrics.json，供 /api/lab/metrics 与算法对比页使用。
评估时 NCF 在“去掉留出项”的矩阵上重新训练一次，避免泄漏。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent / "backend"
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

METHODS = ["popular", "content", "itemcf", "ncf", "hybrid", "hybrid+loc"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--k", type=int, nargs="+", default=[5, 10])
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    from app.core.config import EXPERIMENTS_DIR, settings
    from app.services.recommender.service import TAU_KM, WEIGHTS, _minmax, recommender
    from train_ncf import fit_ncf

    t0 = time.time()
    recommender.load()
    R = recommender.R.tocsr().astype(np.float32)
    n_users, n_items = R.shape
    rng = np.random.default_rng(args.seed)

    # 用户的常住城市坐标：用于“带位置”的混合重排（线上默认带定位，这里作为对照）
    from sqlalchemy import select  # noqa: E402

    from app.db import SessionLocal  # noqa: E402
    from app.models import City, User  # noqa: E402

    with SessionLocal() as db:
        home = {uid: (lat, lng) for uid, lat, lng in db.execute(select(User.id, City.lat, City.lng).join(City, City.id == User.city_id)).all()}
    lat_i = np.radians(np.array([it.lat for it in recommender.items], dtype=np.float64))
    lng_i = np.radians(np.array([it.lng for it in recommender.items], dtype=np.float64))

    def geo_factor(lat: float, lng: float) -> np.ndarray:
        lat0, lng0 = np.radians(lat), np.radians(lng)
        a = np.sin((lat_i - lat0) / 2) ** 2 + np.cos(lat_i) * np.cos(lat0) * np.sin((lng_i - lng0) / 2) ** 2
        d = 6371.0 * 2 * np.arcsin(np.sqrt(a))
        return np.exp(-d / TAU_KM).astype(np.float32)

    # 选评估用户：至少 3 条评分且有一条 >= 4 分；随机留出一条高分
    held: dict[int, tuple[int, float]] = {}
    R_eval = R.tolil()
    for u in range(n_users):
        s, e = R.indptr[u], R.indptr[u + 1]
        cols, vals = R.indices[s:e].tolist(), R.data[s:e].tolist()
        pos = [c for c, v in zip(cols, vals) if v >= 4.0]
        if len(cols) >= 3 and pos:
            h = int(rng.choice(pos))
            held[u] = (h, float(vals[cols.index(h)]))
            R_eval[u, h] = 0.0
    R_eval = R_eval.tocsr()
    R_eval.eliminate_zeros()
    print(f"[data] mode={settings.data_mode} users={n_users} items={n_items} ratings={R.nnz} eval_users={len(held)}")

    # 把去掉留出项的矩阵换进引擎，保证内容 / ItemCF 的计算与线上一致
    recommender.R = R_eval
    recommender._rebuild_centered()
    model, info = fit_ncf(R_eval, epochs=args.epochs, seed=args.seed, verbose=False)
    recommender.ncf = model
    recommender.ncf_user_pos = {u: i for i, u in enumerate(recommender.user_ids)}
    print(f"[ncf] retrained on eval matrix, val_rmse={info['val_rmse']:.4f}")

    kmax = max(args.k)
    hits = {m: {k: 0 for k in args.k} for m in METHODS}
    rr = {m: 0.0 for m in METHODS}
    shown = {m: set() for m in METHODS}
    ncf_sq_err = []
    ncf_abs_err = []
    cold_users = 0
    cold_hits = {m: {k: 0 for k in args.k} for m in ("popular", "content", "ncf", "hybrid", "hybrid+loc")}

    popular = recommender.popular_scores()
    season = recommender.season_scores()
    type_scores_cache: dict[int, np.ndarray] = {}
    for u, (h, true_score) in held.items():
        uid = recommender.user_ids[u]
        row = R_eval.getrow(u)
        mask = np.ones(n_items, dtype=bool)
        mask[row.indices] = False
        mask[h] = True  # 留出项本身必须允许被推荐
        C, C_type, _ = recommender.content_scores(uid)
        I = recommender.itemcf_scores(uid)
        pred = model.predict_all(u)
        N = _minmax(pred)
        ncf_sq_err.append((float(pred[h]) - true_score) ** 2)
        ncf_abs_err.append(abs(float(pred[h]) - true_score))
        scores = {"popular": popular, "content": C, "itemcf": I if I is not None else popular, "ncf": N}
        parts = {"content": C, "type": _minmax(C_type), "popularity": recommender.popularity, "season": season, "ncf": N}
        if I is not None:
            parts["itemcf"] = I
        w = {k: WEIGHTS[k] for k in parts}
        scores["hybrid"] = sum(w[k] * parts[k] for k in parts) / sum(w.values())
        if uid in home:
            scores["hybrid+loc"] = scores["hybrid"] * (0.5 + 0.5 * geo_factor(*home[uid]))
        else:
            scores["hybrid+loc"] = scores["hybrid"]

        is_cold = row.nnz <= 5
        cold_users += int(is_cold)
        for m, s in scores.items():
            order = np.argsort(-np.where(mask, s, -np.inf))[:kmax]
            shown[m].update(order.tolist())
            rank = int(np.where(order == h)[0][0]) + 1 if h in order else None
            rr[m] += 0.0 if rank is None else 1.0 / rank
            for k in args.k:
                hit = rank is not None and rank <= k
                hits[m][k] += int(hit)
                if is_cold and m in cold_hits:
                    cold_hits[m][k] += int(hit)

    n_eval = len(held)
    metrics = {m: {f"hit@{k}": round(hits[m][k] / n_eval, 4) for k in args.k} for m in METHODS}
    for m in METHODS:
        # 留一法每个用户只有 1 个留出的相关项：recall@K 与 hit@K 数值相同；F1 由 precision 与 recall 的调和平均得到
        p = hits[m][kmax] / n_eval / kmax
        r = hits[m][kmax] / n_eval
        f1 = 2 * p * r / (p + r) if (p + r) > 0 else 0.0
        metrics[m][f"precision@{kmax}"] = round(p, 4)
        metrics[m][f"recall@{kmax}"] = round(r, 4)
        metrics[m][f"f1@{kmax}"] = round(f1, 4)
        metrics[m]["mrr"] = round(rr[m] / n_eval, 4)
        metrics[m][f"coverage@{kmax}"] = round(len(shown[m]) / n_items, 4)
    cold = {m: {f"hit@{k}": round(cold_hits[m][k] / cold_users, 4) if cold_users else None for k in args.k} for m in cold_hits}

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": "tourism",
        "dataset_label": "智慧旅游景点数据集（自建）",
        "data_mode": settings.data_mode,
        "protocol": "leave-one-out：每个用户随机留出 1 条 ≥4 分的评分，NCF 在剩余矩阵上重训；hybrid 不带位置，hybrid+loc 以用户常住城市为位置乘以距离因子",
        "n_users": n_eval,
        "n_items": int(n_items),
        "n_ratings": int(R.nnz),
        "cold_start_threshold": "剩余评分 ≤ 5 条的用户",
        "cold_start_users": cold_users,
        "methods": METHODS,
        "metrics": metrics,
        "cold_start": cold,
        "ncf_rmse": round(float(np.sqrt(np.mean(ncf_sq_err))), 4),
        "ncf_mae": round(float(np.mean(ncf_abs_err)), 4),
        "weights": WEIGHTS,
    }
    EXPERIMENTS_DIR.mkdir(parents=True, exist_ok=True)
    (EXPERIMENTS_DIR / "metrics.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"{'method':12s}" + "".join(f"{f'hit@{k}':>10s}" for k in args.k) + f"{'mrr':>10s}{'cov':>8s}")
    for m in METHODS:
        print(f"{m:12s}" + "".join(f"{metrics[m][f'hit@{k}']:10.3f}" for k in args.k) + f"{metrics[m]['mrr']:10.3f}{metrics[m][f'coverage@{kmax}']:8.3f}")
    print(f"ncf rmse on held-out: {out['ncf_rmse']:.4f}；mae: {out['ncf_mae']:.4f}；cold-start users: {cold_users}")
    print(f"[done] -> {EXPERIMENTS_DIR / 'metrics.json'} ({time.time() - t0:.1f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
