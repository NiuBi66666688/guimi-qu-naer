"""训练 NCF（GMF + MLP）并导出 models/ncf.pt 与 models/ncf_meta.json。

用法（在 backend 目录下）：
    .venv\\Scripts\\python.exe ..\\ml\\train_ncf.py --epochs 30

索引与线上保持一致：直接复用推荐引擎加载后的用户/景点顺序，
这样服务启动时 meta 校验一定通过。evaluate.py 复用这里的 fit_ncf 做留一法评估。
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

import numpy as np  # noqa: E402


def fit_ncf(
    R,
    epochs: int = 30,
    batch: int = 256,
    lr: float = 1e-3,
    neg_ratio: float = 0.0,
    seed: int = 42,
    val_per_user: int = 1,
    verbose: bool = True,
):
    """在评分矩阵 R（scipy csr，用户 × 景点，只含观测评分）上训练 NCF。

    返回 (model, info)。info 含 val_rmse / val_mae / 样本数。
    """
    import torch

    from app.ml.ncf import NCF

    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    R = R.tocsr()
    n_users, n_items = R.shape

    train_rows, val_rows = [], []
    for u in range(n_users):
        start, end = R.indptr[u], R.indptr[u + 1]
        pairs = list(zip(R.indices[start:end].tolist(), R.data[start:end].tolist()))
        if len(pairs) >= 2 and val_per_user > 0:
            pick = set(rng.choice(len(pairs), size=min(val_per_user, len(pairs) - 1), replace=False).tolist())
            for k, p in enumerate(pairs):
                (val_rows if k in pick else train_rows).append((u, p[0], p[1]))
        else:
            train_rows.extend((u, c, v) for c, v in pairs)

    if neg_ratio > 0:  # 可选负采样：未评分景点目标设为最低分（会把 RMSE 拉高，默认关闭）
        rated_sets = [set(R.indices[R.indptr[u] : R.indptr[u + 1]].tolist()) for u in range(n_users)]
        for _ in range(int(len(train_rows) * neg_ratio)):
            u = int(rng.integers(0, n_users))
            for _try in range(20):
                i = int(rng.integers(0, n_items))
                if i not in rated_sets[u]:
                    break
            train_rows.append((u, i, 1.0))

    rows = np.array(train_rows, dtype=np.float32)
    val = np.array(val_rows, dtype=np.float32).reshape(-1, 3)
    if verbose:
        print(f"[data] users={n_users} items={n_items} ratings={R.nnz} train={len(rows)} val={len(val)}")

    users = torch.tensor(rows[:, 0], dtype=torch.long)
    items = torch.tensor(rows[:, 1], dtype=torch.long)
    scores = torch.tensor(rows[:, 2], dtype=torch.float32)
    has_val = len(val) > 0
    if has_val:
        v_users = torch.tensor(val[:, 0], dtype=torch.long)
        v_items = torch.tensor(val[:, 1], dtype=torch.long)
        v_scores = torch.tensor(val[:, 2], dtype=torch.float32)

    model = NCF(n_users, n_items)
    opt = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=1e-5)
    loss_fn = torch.nn.MSELoss()
    best_rmse, best_state = float("inf"), None
    n = len(rows)
    for epoch in range(1, epochs + 1):
        model.train()
        perm = torch.randperm(n)
        total = 0.0
        for start in range(0, n, batch):
            idx = perm[start : start + batch]
            opt.zero_grad()
            loss = loss_fn(model(users[idx], items[idx]), scores[idx])
            loss.backward()
            opt.step()
            total += float(loss) * len(idx)
        model.eval()
        v_rmse = v_mae = float("nan")
        with torch.no_grad():
            if has_val:
                v_pred = model(v_users, v_items)
                v_rmse = float(torch.sqrt(torch.mean((v_pred - v_scores) ** 2)))
                v_mae = float(torch.mean(torch.abs(v_pred - v_scores)))
        if verbose and (epoch <= 3 or epoch % 10 == 0 or epoch == epochs):
            print(f"[epoch {epoch:02d}] train_mse={total / n:.4f} val_rmse={v_rmse:.4f} val_mae={v_mae:.4f}")
        if has_val and v_rmse < best_rmse:
            best_rmse, best_state = v_rmse, {k: v.clone() for k, v in model.state_dict().items()}
    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()
    return model, {"val_rmse": best_rmse if has_val else None, "train_samples": int(n), "val_samples": int(len(val)), "epochs": epochs}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch", type=int, default=256)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--neg-ratio", type=float, default=0.0, help="额外采样的未评分样本比例；显式评分任务默认 0（加负样本会把 RMSE 拉高约 0.5）")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    import torch

    from app.core.config import MODELS_DIR, settings
    from app.services.recommender.service import recommender

    t0 = time.time()
    recommender.load()
    model, info = fit_ncf(recommender.R, epochs=args.epochs, batch=args.batch, lr=args.lr, neg_ratio=args.neg_ratio, seed=args.seed)
    print(f"[fit] mode={settings.data_mode} val_rmse={info['val_rmse']:.4f} ({time.time() - t0:.1f}s)")

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), MODELS_DIR / "ncf.pt")
    meta = {
        "user_ids": list(recommender.user_ids),
        "item_ids": [it.id for it in recommender.items],
        "n_users": int(recommender.R.shape[0]),
        "n_items": int(recommender.R.shape[1]),
        "gmf_dim": 16,
        "mlp_dim": 32,
        "epochs": args.epochs,
        "neg_ratio": args.neg_ratio,
        "train_samples": info["train_samples"],
        "val_samples": info["val_samples"],
        "val_rmse": None if info["val_rmse"] is None else round(info["val_rmse"], 4),
        "data_mode": settings.data_mode,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    (MODELS_DIR / "ncf_meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    print(f"[done] -> {MODELS_DIR / 'ncf.pt'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
