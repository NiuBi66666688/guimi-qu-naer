"""在 MovieLens 100K 全量评分上训练 NCF，供“算法对比”页切换数据集后的在线影片推荐使用。

用法（在 backend 目录下）：
    .venv\\Scripts\\python.exe ..\\ml\\train_ncf_movielens.py --epochs 30

导出 models/ncf_movielens.pt 与 models/ncf_movielens_meta.json；
网络结构与超参与智慧旅游数据集上的 NCF 完全一致（GMF 16 + MLP 32→64→32→16，MSE，Adam，30 轮）。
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


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    import torch

    from evaluate_movielens import DATA_DIR, load_ml100k
    from train_ncf import fit_ncf

    t0 = time.time()
    user_ids, item_ids, R, G = load_ml100k(DATA_DIR)
    print(f"[data] users={len(user_ids)} items={len(item_ids)} ratings={R.nnz}")
    model, info = fit_ncf(R, epochs=args.epochs, seed=args.seed, verbose=True)
    print(f"[fit] val_rmse={info['val_rmse']:.4f} ({time.time() - t0:.1f}s)")

    models_dir = HERE.parent / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), models_dir / "ncf_movielens.pt")
    meta = {
        "dataset": "movielens",
        "n_users": int(R.shape[0]),
        "n_items": int(R.shape[1]),
        "user_ids": [int(u) for u in user_ids],
        "movie_ids": [int(i) for i in item_ids],
        "gmf_dim": 16,
        "mlp_dim": 32,
        "epochs": args.epochs,
        "train_samples": info["train_samples"],
        "val_samples": info["val_samples"],
        "val_rmse": None if info["val_rmse"] is None else round(info["val_rmse"], 4),
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    (models_dir / "ncf_movielens_meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    print(f"[done] -> {models_dir / 'ncf_movielens.pt'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())