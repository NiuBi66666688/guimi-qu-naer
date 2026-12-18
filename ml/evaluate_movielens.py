"""第二数据集（MovieLens 100K）留一法评估：验证推荐算法在不同数据上的表现。

数据：GroupLens MovieLens 100K（943 用户 × 1682 电影，100,000 条 1~5 分评分，
data/raw/movielens/ 下的 u.data、u.item）。电影的类型（19 个题材标记）充当内容特征。

用法（在 backend 目录下）：
    .venv\\Scripts\\python.exe ..\\ml\\evaluate_movielens.py --epochs 30

流程与 ml/evaluate.py（智慧旅游数据集）保持一致：每个用户随机留出 1 条 ≥4 分的评分，
留出的评分从矩阵中移除后，重新计算内容 / ItemCF 打分并重训 NCF；
指标为 hit@5、hit@10、precision@10、recall@10、f1@10、mrr、coverage@10，
以及 NCF 在留出项上的 RMSE 与 MAE。输出 experiments/metrics_movielens.json。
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
DATA_DIR = HERE.parent / "data" / "raw" / "movielens"
EXPERIMENTS_DIR = HERE.parent / "experiments"
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
from scipy import sparse  # noqa: E402
from sklearn.preprocessing import normalize  # noqa: E402

METHODS = ["popular", "content", "itemcf", "ncf", "hybrid"]
# 旅游数据集原权重：ncf 0.10 / itemcf 0.20 / content 0.20 / type 0.20 / popularity 0.20 / season 0.10。
# 电影数据没有季节与地理位置，内容两路（type + 文本）合并为题材特征一路（0.20 + 0.20 = 0.40），权重按原比例归一化。
WEIGHTS = {"ncf": 0.10, "itemcf": 0.20, "content": 0.40, "popularity": 0.20}


def _minmax(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float32)
    lo, hi = float(x.min()), float(x.max())
    if hi - lo < 1e-12:
        return np.zeros_like(x)
    return (x - lo) / (hi - lo)


def load_ml100k(root: Path):
    """读取 u.data → (users, items, R)；u.item → (item_ids, 题材矩阵 G)。"""
    users, items, rows, cols, vals = set(), set(), [], [], []
    for line in (root / "u.data").read_text(encoding="latin-1").splitlines():
        if not line.strip():
            continue
        u, i, r, _ts = line.split("\t")
        users.add(int(u))
        items.add(int(i))
        rows.append(int(u))
        cols.append(int(i))
        vals.append(float(r))
    user_ids = sorted(users)
    item_ids = sorted(items)
    up = {u: k for k, u in enumerate(user_ids)}
    ip = {i: k for k, i in enumerate(item_ids)}
    R = sparse.csr_matrix(
        (np.asarray(vals, dtype=np.float32), (np.asarray([up[r] for r in rows]), np.asarray([ip[c] for c in cols]))),
        shape=(len(user_ids), len(item_ids)),
    )

    genres = []
    for line in (root / "u.item").read_text(encoding="latin-1").splitlines():
        if not line.strip():
            continue
        parts = line.split("|")
        mid = int(parts[0])
        if mid in ip:
            genres.append((ip[mid], [float(x) for x in parts[5:24]]))
    G = np.zeros((len(item_ids), 19), dtype=np.float32)
    for idx, flags in genres:
        G[idx] = flags
    return user_ids, item_ids, R, G


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--k", type=int, nargs="+", default=[5, 10])
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    from train_ncf import fit_ncf

    t0 = time.time()
    user_ids, item_ids, R, G = load_ml100k(DATA_DIR)
    n_users, n_items = R.shape
    rng = np.random.default_rng(args.seed)
    print(f"[data] users={n_users} items={n_items} ratings={R.nnz}")

    # 留一法：每个有 ≥3 条评分且存在 ≥4 分评分的用户，随机留出 1 条高分评分
    held: dict[int, tuple[int, float]] = {}
    R_lil = R.tolil()
    for u in range(n_users):
        s, e = R.indptr[u], R.indptr[u + 1]
        cols, vals = R.indices[s:e].tolist(), R.data[s:e].tolist()
        pos = [c for c, v in zip(cols, vals) if v >= 4.0]
        if len(cols) >= 3 and pos:
            h = int(rng.choice(pos))
            held[u] = (h, float(vals[cols.index(h)]))
            R_lil[u, h] = 0.0
    R_eval = R_lil.tocsr()
    R_eval.eliminate_zeros()
    print(f"[data] eval_users={len(held)} ratings_in_eval={R_eval.nnz}")

    # ---- 内容（题材）相似度 ----
    C_type = normalize(sparse.csr_matrix(G), norm="l2", axis=1).tocsr()

    # ---- 隐式 ItemCF：喜欢（≥4 分）的“共喜余弦” ----
    liked = R_eval.copy()
    liked.data = (liked.data >= 4).astype(np.float32)
    Lt = normalize(liked.T.tocsr(), norm="l2", axis=1)
    S = (Lt @ Lt.T).tocsr().astype(np.float32)
    S.setdiag(0.0)
    S.data[S.data < 0.05] = 0.0
    S.eliminate_zeros()

    # ---- 热门榜（用全量评分的条数与均分，与旅游数据集一致）----
    cnt = np.asarray(R.getnnz(axis=0)).ravel().astype(np.float32)
    avg = np.asarray(R.sum(axis=0)).ravel() / np.maximum(cnt, 1)
    popular = 0.6 * _minmax(np.log1p(cnt)) + 0.4 * (avg / 5.0)
    popular = popular.astype(np.float32)

    # ---- NCF：在去掉留出项的矩阵上重训 ----
    model, info = fit_ncf(R_eval, epochs=args.epochs, seed=args.seed, verbose=False)
    print(f"[ncf] retrained on eval matrix, val_rmse={info['val_rmse']:.4f}")

    kmax = max(args.k)
    hits = {m: {k: 0 for k in args.k} for m in METHODS}
    rr = {m: 0.0 for m in METHODS}
    shown = {m: set() for m in METHODS}
    ncf_sq_err, ncf_abs_err = [], []

    for u, (h, true_score) in held.items():
        row = R_eval.getrow(u)
        rated_cols = row.indices.tolist()
        rated_vals = row.data.tolist()
        mask = np.ones(n_items, dtype=bool)
        mask[rated_cols] = False
        mask[h] = True

        # 内容：按 (r-3)/2 加权平均用户题材画像
        w = np.array([(r - 3.0) / 2.0 for r in rated_vals], dtype=np.float32)
        if len(rated_cols):
            type_vec = np.asarray(C_type[rated_cols].multiply(w[:, None]).sum(axis=0)).ravel() / (np.abs(w).sum() + 1e-9)
            type_vec = type_vec / (np.linalg.norm(type_vec) + 1e-9)
        else:
            type_vec = np.zeros(19, dtype=np.float32)
        content = np.asarray(C_type @ type_vec).ravel().astype(np.float32)

        # ItemCF
        iw = np.zeros(n_items, dtype=np.float32)
        if any(r >= 4 for r in rated_vals):
            for j, r in zip(rated_cols, rated_vals):
                if r >= 4:
                    iw[j] = min(1.0, 0.5 + (r - 4) * 0.5)
        else:
            for j, r in zip(rated_cols, rated_vals):
                iw[j] = (r - 3.0) / 2.0
        icf_raw = np.asarray(S @ iw).ravel().astype(np.float32)
        icf_raw[rated_cols] = 0.0
        icf_raw[icf_raw < 0] = 0.0
        itemcf = _minmax(icf_raw) if icf_raw.any() else popular

        pred = model.predict_all(u)
        ncf = _minmax(pred)
        ncf_sq_err.append((float(pred[h]) - true_score) ** 2)
        ncf_abs_err.append(abs(float(pred[h]) - true_score))

        parts = {"content": content, "popularity": popular, "itemcf": itemcf, "ncf": ncf}
        wsum = sum(WEIGHTS[k] for k in parts)
        hybrid = sum(WEIGHTS[k] * parts[k] for k in parts) / wsum

        scores = {"popular": popular, "content": content, "itemcf": itemcf, "ncf": ncf, "hybrid": hybrid.astype(np.float32)}
        for m, s in scores.items():
            order = np.argsort(-np.where(mask, s, -np.inf))[:kmax]
            shown[m].update(order.tolist())
            rank = int(np.where(order == h)[0][0]) + 1 if h in order else None
            rr[m] += 0.0 if rank is None else 1.0 / rank
            for k in args.k:
                hits[m][k] += int(rank is not None and rank <= k)

    n_eval = len(held)
    metrics = {m: {f"hit@{k}": round(hits[m][k] / n_eval, 4) for k in args.k} for m in METHODS}
    for m in METHODS:
        p = hits[m][kmax] / n_eval / kmax
        r = hits[m][kmax] / n_eval
        f1 = 2 * p * r / (p + r) if (p + r) > 0 else 0.0
        metrics[m][f"precision@{kmax}"] = round(p, 4)
        metrics[m][f"recall@{kmax}"] = round(r, 4)
        metrics[m][f"f1@{kmax}"] = round(f1, 4)
        metrics[m]["mrr"] = round(rr[m] / n_eval, 4)
        metrics[m][f"coverage@{kmax}"] = round(len(shown[m]) / n_items, 4)

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": "movielens",
        "dataset_label": "MovieLens 100K（电影评分）",
        "dataset_source": "GroupLens MovieLens 100K：943 用户 × 1682 电影，100,000 条 1~5 分评分",
        "protocol": "leave-one-out：每个用户随机留出 1 条 ≥4 分的评分，NCF 在剩余矩阵上重训；电影数据无季节与地理位置，内容特征为 19 个题材标记",
        "n_users": n_eval,
        "n_items": int(n_items),
        "n_ratings": int(R.nnz),
        "methods": METHODS,
        "metrics": metrics,
        "ncf_rmse": round(float(np.sqrt(np.mean(ncf_sq_err))), 4),
        "ncf_mae": round(float(np.mean(ncf_abs_err)), 4),
        "weights": WEIGHTS,
    }
    EXPERIMENTS_DIR.mkdir(parents=True, exist_ok=True)
    (EXPERIMENTS_DIR / "metrics_movielens.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"{'method':12s}" + "".join(f"{f'hit@{k}':>9s}" for k in args.k) + f"{'p@10':>9s}{'r@10':>9s}{'f1@10':>9s}{'mrr':>9s}{'cov':>8s}")
    for m in METHODS:
        print(
            f"{m:12s}"
            + "".join(f"{metrics[m][f'hit@{k}']:9.3f}" for k in args.k)
            + f"{metrics[m][f'precision@{kmax}']:9.4f}{metrics[m][f'recall@{kmax}']:9.4f}{metrics[m][f'f1@{kmax}']:9.4f}{metrics[m]['mrr']:9.4f}{metrics[m][f'coverage@{kmax}']:8.3f}"
        )
    print(f"ncf rmse: {out['ncf_rmse']:.4f}  mae: {out['ncf_mae']:.4f}")
    print(f"[done] -> {EXPERIMENTS_DIR / 'metrics_movielens.json'} ({time.time() - t0:.1f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())