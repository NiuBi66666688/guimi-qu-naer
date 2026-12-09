"""临时脚本：在真实数据的留一法评估上比较几组混合权重（NCF 只训练一次）。

用法（在 backend 目录下）：.venv\\Scripts\\python.exe ..\\ml\\tune_weights.py --epochs 30
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent / "backend"
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

PRESETS = {
    "A 现行(ncf.45/itemcf.25/type.15/content.10)": {"ncf": 0.45, "itemcf": 0.25, "type": 0.15, "content": 0.10, "popularity": 0.05, "season": 0.05},
    "B 内容优先": {"content": 0.30, "type": 0.20, "itemcf": 0.10, "ncf": 0.10, "popularity": 0.20, "season": 0.10},
    "C 均衡": {"content": 0.25, "type": 0.20, "itemcf": 0.15, "ncf": 0.15, "popularity": 0.15, "season": 0.10},
    "D 内容+热度": {"content": 0.35, "type": 0.20, "itemcf": 0.10, "ncf": 0.05, "popularity": 0.20, "season": 0.10},
    "E 协同加强": {"content": 0.20, "type": 0.20, "itemcf": 0.20, "ncf": 0.10, "popularity": 0.20, "season": 0.10},
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--k", type=int, nargs="+", default=[5, 10])
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    from sqlalchemy import select

    from app.db import SessionLocal
    from app.models import City, User
    from app.services.recommender.service import TAU_KM, _minmax, recommender
    from train_ncf import fit_ncf

    t0 = time.time()
    recommender.load()
    R = recommender.R.tocsr().astype(np.float32)
    n_users, n_items = R.shape
    rng = np.random.default_rng(args.seed)
    held = {}
    R_eval = R.tolil()
    for u in range(n_users):
        s, e = R.indptr[u], R.indptr[u + 1]
        cols, vals = R.indices[s:e].tolist(), R.data[s:e].tolist()
        pos = [c for c, v in zip(cols, vals) if v >= 4.0]
        if len(cols) >= 3 and pos:
            h = int(rng.choice(pos))
            held[u] = h
            R_eval[u, h] = 0.0
    R_eval = R_eval.tocsr()
    R_eval.eliminate_zeros()
    recommender.R = R_eval
    recommender._rebuild_centered()
    model, _ = fit_ncf(R_eval, epochs=args.epochs, seed=args.seed, verbose=False)

    with SessionLocal() as db:
        home = {uid: (lat, lng) for uid, lat, lng in db.execute(select(User.id, City.lat, City.lng).join(City, City.id == User.city_id)).all()}
    lat_i = np.radians(np.array([it.lat for it in recommender.items], dtype=np.float64))
    lng_i = np.radians(np.array([it.lng for it in recommender.items], dtype=np.float64))

    def geo_factor(lat: float, lng: float) -> np.ndarray:
        lat0, lng0 = np.radians(lat), np.radians(lng)
        a = np.sin((lat_i - lat0) / 2) ** 2 + np.cos(lat_i) * np.cos(lat0) * np.sin((lng_i - lng0) / 2) ** 2
        return np.exp(-6371.0 * 2 * np.arcsin(np.sqrt(a)) / TAU_KM).astype(np.float32)

    kmax = max(args.k)
    hits = {name: {loc: {k: 0 for k in args.k} for loc in (False, True)} for name in PRESETS}
    popular = recommender.popular_scores()
    season = recommender.season_scores()
    content_only = {k: 0 for k in args.k}
    for u, h in held.items():
        uid = recommender.user_ids[u]
        row = R_eval.getrow(u)
        mask = np.ones(n_items, dtype=bool)
        mask[row.indices] = False
        mask[h] = True
        C, C_type, _ = recommender.content_scores(uid)
        I = recommender.itemcf_scores(uid)
        N = _minmax(model.predict_all(u))
        parts = {"content": C, "type": _minmax(C_type), "popularity": recommender.popularity, "season": season, "ncf": N}
        if I is not None:
            parts["itemcf"] = I
        g = (0.5 + 0.5 * geo_factor(*home[uid])) if uid in home else None
        order = np.argsort(-np.where(mask, C, -np.inf))[:kmax]
        rank = int(np.where(order == h)[0][0]) + 1 if h in order else None
        for k in args.k:
            content_only[k] += int(rank is not None and rank <= k)
        for name, w in PRESETS.items():
            total = sum(w[k] * parts[k] for k in parts) / sum(w[k] for k in parts)
            for loc in (False, True):
                s = total * g if (loc and g is not None) else total
                order = np.argsort(-np.where(mask, s, -np.inf))[:kmax]
                rank = int(np.where(order == h)[0][0]) + 1 if h in order else None
                for k in args.k:
                    hits[name][loc][k] += int(rank is not None and rank <= k)

    n = len(held)
    print(f"eval users={n} items={n_items} ({time.time() - t0:.0f}s)")
    print(f"{'content only':44s}" + "".join(f"{content_only[k] / n:8.3f}" for k in args.k))
    for name in PRESETS:
        print(f"{name:44s}" + "".join(f"{hits[name][False][k] / n:8.3f}" for k in args.k) + "   +loc" + "".join(f"{hits[name][True][k] / n:8.3f}" for k in args.k))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
