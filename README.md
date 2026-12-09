# 闺蜜去哪儿（Guimi, Where To?）

> 页面里她叫得亲热点：“闺蜜，您去哪啊？”

一个可解释的旅游景点推荐系统：同一个用户，五种算法，并排比较。课程设计作品，非商用。

> 核心在推荐引擎，前端只是把引擎做的事讲清楚：推荐会随用户变化、画像由行为实时生成、算法差异可被看见。

## 能做什么

- **冷启动推荐**：注册时选几类感兴趣的景点，立刻得到基于内容的推荐和理由
- **五种算法可切换**：热门榜、基于内容（类型 + 文本）、ItemCF、NCF（GMF + MLP）、混合重排
- **推荐可解释**：每条推荐给出主因（类型匹配 / 相似用户喜欢 / 文本相似 / 距离近）和分项得分；可选大模型润色，未配置 Key 时自动回退规则文本
- **画像实时更新**：评分与收藏直接改写 10 维偏好向量、标签和统计
- **算法对比页**：同一身份下五种算法并排，标出“只有这种算法推出来”的景点，并展示离线评估指标
- **埋点与实验**：曝光 / 点击 / 评分 / 收藏事件批量上报，为后续 A/B 实验留接口

## 架构

```
frontend/  Vite + React 18 + TypeScript + Tailwind v4
backend/   FastAPI + SQLAlchemy + SQLite
  app/services/recommender/   推荐引擎（画像、召回、打分、重排、解释）
  app/ml/ncf.py               NCF 模型（GMF + MLP，PyTorch）
  app/services/explain.py     规则解释 + 大模型润色（OpenAI 兼容协议，多厂商预设）
  app/api/                    接口层
ml/         训练与评估脚本（NCF 训练、离线评估）
pipeline/   真实数据清洗与用户行为模拟
data/       数据库（sample.db 演示库自动生成；app.db 真实数据）
models/     训练产物（ncf.pt + ncf_meta.json）
experiments/ 评估结果（metrics.json）
```

## 快速开始

### 后端（Python 3.12）

```bash
cd backend
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -e .        # Windows
# macOS / Linux: uv pip install --python .venv/bin/python -e .
uv pip install --python .venv/Scripts/python.exe torch --index-url https://download.pytorch.org/whl/cpu
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8020
```

首次启动会自动生成样例库（184 个景点、15 座城市、409 位用户、6000+ 条评分、9 个演示账号），约 25 秒。

### 前端（Node 18+）

```bash
cd frontend
npm install
npm run dev          # http://localhost:5174 ，/api 代理到 8020
```

### 演示账号

九个演示账号密码均为 `demo1234`，也可在首页一键进入：`demo_family`、`demo_history`、`demo_hiker`、`demo_city`、`demo_museum`、`demo_weekend`、`demo_photo`、`demo_food`、`demo_red`。

### 配置

```bash
cp .env.example .env
```

| 变量 | 说明 |
| --- | --- |
| `DATA_MODE` | `mock` 用样例库；`real` 用 `data/app.db` |
| `JWT_SECRET` | 生产环境务必更换 |
| `LLM_PROVIDER` | `qwen` / `qwen-intl` / `deepseek` / `zhipu` / `moonshot` / `openai` |
| `LLM_API_KEY` | 留空时推荐理由使用规则生成 |

## 推荐算法

| 算法 | 信号 | 适用 |
| --- | --- | --- |
| 热门榜 | 整体热度 | 新用户、基线 |
| 基于内容 | 用户偏好向量 × 景点类型/文本相似度（α = 0.6） | 冷启动、可解释 |
| ItemCF | 隐式“共喜”相似度：4 分及以上视为喜欢，按评分加权求和 | 有一定评分量 |
| NCF | GMF(16) + MLP(32) | 评分量充足 |
| 混合重排 | NCF 0.45 / ItemCF 0.25 / 内容 0.10 / 类型 0.15 / 热度 0.05，距离按 τ = 100 km 衰减，含季节因子 | 默认 |

NCF 模型缺失或与当前数据池不一致时自动回退到基于内容，接口始终可用。

## 主要接口

```
GET  /api/recommendations?algorithm=popular|content|itemcf|ncf|hybrid&k=12&lat=&lng=&city_id=&explain=rule|llm
GET  /api/lab/compare?k=8              五种算法并排
GET  /api/lab/metrics                  离线评估结果
GET  /api/me/profile                   画像（偏好向量、标签、统计）
GET  /api/me/history                   评分与收藏历史
POST /api/ratings  POST /api/favorites 评分 / 收藏（切换）
POST /api/events/batch                 埋点
GET  /api/attractions  /api/attractions/{id}  /similar  /reviews  /reviews/summary
POST /api/auth/register|login|demo-login
```

所有响应带 `X-Data-Mode` 头，标明当前是演示库还是真实数据。

## 数据说明

演示库是为展示系统行为而生成的样例数据，评分来源分为 `real`（注册用户）、`simulated`（模拟用户）、`demo`（演示账号）三类，接口会标注来源。接入真实数据集后把 `DATA_MODE` 改为 `real` 即可，无需改代码。

## 作者

- GitHub：https://github.com/NiuBi66666688
- 邮箱：227110038@qq.com

## 许可

MIT
