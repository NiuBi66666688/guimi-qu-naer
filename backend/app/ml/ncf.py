"""NCF：GMF 与 MLP 双分支（He 等，2017），输出 1 到 5 分。"""

from __future__ import annotations

import numpy as np


class NCF:
    """延迟导入 torch：没装 torch 时其余功能照常运行。"""

    def __init__(self, n_users: int, n_items: int, gmf_dim: int = 16, mlp_dim: int = 32):
        import torch
        import torch.nn as nn

        self.torch = torch
        self.n_users, self.n_items = n_users, n_items

        class _Net(nn.Module):
            def __init__(self):
                super().__init__()
                self.user_gmf = nn.Embedding(n_users, gmf_dim)
                self.item_gmf = nn.Embedding(n_items, gmf_dim)
                self.user_mlp = nn.Embedding(n_users, mlp_dim)
                self.item_mlp = nn.Embedding(n_items, mlp_dim)
                self.mlp = nn.Sequential(
                    nn.Linear(mlp_dim * 2, 64), nn.ReLU(), nn.Dropout(0.2),
                    nn.Linear(64, 32), nn.ReLU(),
                    nn.Linear(32, 16), nn.ReLU(),
                )
                self.out = nn.Linear(gmf_dim + 16, 1)
                for emb in (self.user_gmf, self.item_gmf, self.user_mlp, self.item_mlp):
                    nn.init.normal_(emb.weight, std=0.01)

            def forward(self, u, i):
                g = self.user_gmf(u) * self.item_gmf(i)
                m = self.mlp(torch.cat([self.user_mlp(u), self.item_mlp(i)], dim=-1))
                return 1 + 4 * torch.sigmoid(self.out(torch.cat([g, m], dim=-1))).squeeze(-1)

        self.net = _Net()

    # 训练相关 -----------------------------------------------------------
    def parameters(self):
        return self.net.parameters()

    def train(self, mode: bool = True):
        self.net.train(mode)
        return self

    def eval(self):
        self.net.eval()
        return self

    def __call__(self, users, items):
        return self.net(users, items)

    def state_dict(self):
        return self.net.state_dict()

    def load_state_dict(self, state):
        self.net.load_state_dict(state)

    # 推理 ---------------------------------------------------------------
    def predict_all(self, user_idx: int, batch: int = 2048) -> np.ndarray:
        torch = self.torch
        self.net.eval()
        out = []
        with torch.no_grad():
            for start in range(0, self.n_items, batch):
                items = torch.arange(start, min(start + batch, self.n_items), dtype=torch.long)
                users = torch.full_like(items, user_idx)
                out.append(self.net(users, items).cpu().numpy())
        return np.concatenate(out).astype(np.float32)
