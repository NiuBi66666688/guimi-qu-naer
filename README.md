# 闺蜜去哪儿（Guimi, Where To?）

> 页面里她叫得亲热点：“闺蜜，您去哪啊？”

一个可解释的旅游景点推荐系统：同一个用户，五种算法，并排比较。课程设计作品，非商用。

> 核心在推荐引擎，前端只是把引擎做的事讲清楚：推荐会随用户变化、画像由行为实时生成、算法差异可被看见。

## 效果预览

截图全部来自真实数据模式（`DATA_MODE=real`，6,761 个景点 / 349 座城市 / 1,209 位模拟用户 / 41,119 条评分），由 `frontend/scripts/shoot.mjs` 驱动无头 Edge 自动生成，未做修图。

### 宣传首页

滚动叙事：撕纸形状的首屏、描边空心标题、城市点阵地图、按滚动进度绘制的路径与编号照片卡。

![宣传首页首屏：撕纸形状的雪山湖照片与「在你身边的每一个目的地」](docs/screenshots/01-landing-hero.jpg)

| 深色段落：围绕你的偏好排出来的清单 | 六步流程：编号照片卡与虚线路径 |
| --- | --- |
| ![深色段落与城市点阵](docs/screenshots/02-landing-dark.jpg) | ![六步流程上半](docs/screenshots/03-landing-steps.jpg) |
| **六步流程：打分到反馈** | **全幅照片带：你可以信赖的依据** |
| ![六步流程下半](docs/screenshots/04-landing-steps2.jpg) | ![全幅照片带与数据统计](docs/screenshots/05-landing-evidence.jpg) |
| **演示身份轮播** | **开始表单与页脚** |
| ![九个演示身份](docs/screenshots/06-landing-personas.jpg) | ![开始表单与深色页脚](docs/screenshots/07-landing-start.jpg) |

### 功能页

| 系统一览：数据规模与能力概览 | 推荐结果：五种算法切换、距离与理由 |
| --- | --- |
| ![系统一览](docs/screenshots/08-system-overview.jpg) | ![推荐页](docs/screenshots/09-recommend.jpg) |
| **旅行画像：十维雷达图与偏好权重** | **算法对比：离线评估与并排结果** |
| ![旅行画像](docs/screenshots/10-profile.jpg) | ![算法对比](docs/screenshots/11-compare.jpg) |
| **景点库：分类筛选与搜索** | **景点详情：介绍、评分、相似推荐** |
| ![景点库](docs/screenshots/12-attractions.jpg) | ![景点详情](docs/screenshots/13-attraction-detail.jpg) |

手机宽度（390 px）：

![手机首屏](docs/screenshots/14-mobile-hero.jpg)

## 能做什么

- **冷启动推荐**：注册时选几类感兴趣的景点，立刻得到基于内容的推荐和理由
- **五种算法可切换**：热门榜、基于内容（类型 + 文本）、ItemCF、NCF（GMF + MLP）、混合重排
- **推荐可解释**：每条推荐给出主因（类型匹配 / 相似用户喜欢 / 文本相似 / 距离近）和分项得分；可选大模型润色，未配置 Key 时自动回退规则文本
- **画像实时更新**：评分与收藏直接改写 10 维偏好向量、标签和统计
- **算法对比页**：同一身份下五种算法并排，标出“只有这种算法推出来”的景点，并展示离线评估指标；切到 MovieLens 100K 页签时，把用户画像映射成电影题材口味、匹配“观影分身”，给出五列电影片单并可点选题材微调
- **埋点与实验**：曝光 / 点击 / 评分 / 收藏事件批量上报，为后续 A/B 实验留接口

## 架构

```
frontend/  Vite + React 18 + TypeScript + Tailwind v4
backend/   FastAPI + SQLAlchemy + SQLite
  app/services/recommender/   推荐引擎（画像、召回、打分、重排、解释）
  app/services/movielens.py   MovieLens 100K 在线影片推荐（观影分身匹配 + 五种算法片单）
  app/ml/ncf.py               NCF 模型（GMF + MLP，PyTorch）
  app/services/explain.py     规则解释 + 大模型润色（OpenAI 兼容协议，多厂商预设）
  app/api/                    接口层
ml/         训练与评估脚本（NCF 训练、智慧旅游数据集评估、MovieLens 100K 评估与 NCF 训练）
pipeline/   真实数据清洗与用户行为模拟
data/       数据库（sample.db 演示库自动生成；app.db 真实数据）；data/raw/movielens/ 为第二数据集
models/     训练产物（ncf.pt + ncf_meta.json；ncf_movielens.pt + ncf_movielens_meta.json）
experiments/ 评估结果（metrics.json 智慧旅游数据集；metrics_movielens.json MovieLens 100K）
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
| 混合重排 | NCF 0.10 / ItemCF 0.20 / 内容 0.20 / 类型 0.20 / 热度 0.20 / 季节 0.10 | 默认 |

混合重排随后乘上距离因子 `0.5 + 0.5·e^(−d / 100 km)`，再限制同类型扎堆。权重不是拍脑袋定的：六种方法在留一法评估下逐一比较（`experiments/metrics.json`，页面见“算法对比”），hit@10 从热门榜的 0.0074 提升到“混合 + 距离”的 0.0447，对应 precision@10 0.0045、recall@10 0.0447、F1@10 0.0081、MRR 0.0143；NCF 在留出项上的评分预测误差为 RMSE 0.7367、MAE 0.6268。

为了验证算法不是只对单一数据有效，同一套留一法评估流程（相同指标定义）又在公开推荐系统数据集 **MovieLens 100K**（943 用户 × 1682 电影 × 100,000 条 1~5 分评分，以 19 个题材标记作为内容特征；结果在 `experiments/metrics_movielens.json`）上跑了一遍：热门榜 hit@10 0.1465、基于内容 0.0159、ItemCF 0.2686、NCF 0.0754、混合 0.1518；NCF 的 RMSE 0.8923、MAE 0.7119。两个数据集上各方法的排名不同（旅游数据上“混合 + 距离”最好，电影数据上隐式 ItemCF 最好、混合权重未重调），说明混合权重需要结合领域特征来定——这也是系统把五种算法并排展示、把权重公开出来的原因。在“算法对比”页可以在两个数据集之间切换查看这张表。

切到 MovieLens 100K 页签时，表格下方的五列也会换成电影片单：系统把当前用户的旅行画像（10 类偏好）按映射表翻译成 19 维电影题材口味，在 943 位 MovieLens 观众里按题材余弦相似度找到最像的一位“观影分身”（同龄 +0.04、同性别 +0.02 只作小幅加权），再用与离线评估一致的五种算法各出 8 部电影，并标出只有该算法推出来的“个性化”电影。也可以直接点选题材（最多 5 个）微调口味，系统会重新匹配分身并重算五列；不选时按画像自动映射。

NCF 模型缺失或与当前数据池不一致时自动回退到基于内容，接口始终可用。

## 主要接口

```
GET  /api/recommendations?algorithm=popular|content|itemcf|ncf|hybrid&k=12&lat=&lng=&city_id=&explain=rule|llm
GET  /api/lab/compare?k=8&dataset=tourism|movielens&genres=Action,Comedy  五种算法并排（默认 tourism 景点；movielens 返回观影分身与电影片单，genres 为题材微调）
GET  /api/lab/metrics?dataset=tourism|movielens  离线评估结果（默认 tourism）
GET  /api/me/profile                   画像（偏好向量、标签、统计）
GET  /api/me/history                   评分与收藏历史
POST /api/ratings  POST /api/favorites 评分 / 收藏（切换）
POST /api/events/batch                 埋点
GET  /api/attractions  /api/attractions/{id}  /similar  /reviews  /reviews/summary
POST /api/auth/register|login|demo-login
```

所有响应带 `X-Data-Mode` 头，标明当前是演示库还是真实数据。

## 数据说明

系统有两种数据模式，由 `.env` 的 `DATA_MODE` 控制：

| 模式 | 内容 | 怎么生成 |
| --- | --- | --- |
| `mock` | 样例库：15 城 184 个虚构景点、409 位用户、6,284 条评分 | 启动后端时自动生成 `data/sample.db` |
| `real` | 真实景点：去哪儿 349 城 33,174 条景点数据，清洗去重后每城保留信息最完整的前 20 条，共 6,761 个候选；1,200 位模拟用户 41,119 条评分 | 把 CSV 放到 `data/raw/citydata/`，运行 `python pipeline/build_real_db.py --per-city 20 --users 1200` |

真实模式下的数据来源与边界：

- 景点主数据（名称、地址、介绍、评分、门票、开放时间、建议时长与季节、图片）来自去哪儿城市景点数据集，仅用于课程学习与研究，不对外分发。
- 景点配图直接取自数据集原链接，个别 POI 的图片可能与景点本体不符（原数据集错配），不影响推荐逻辑。
- 数据集没有经纬度：能按名称匹配到中文维基百科 / Wikidata 的用真实坐标（CC BY-SA 4.0 / CC0），其余用城市中心点加确定性抖动，`source` 字段标注 `qunar+poi` 或 `qunar+city`，地图上的位置仅供参考。
- 评分与评论全部为程序生成的模拟数据：模拟用户按 8 类旅行人格和各自的“口味标签”产生偏好，每条评分带 `source=simulated`；9 个演示账号的评分带 `source=demo`。接口 `/api/meta/data-info` 会返回这些说明。
- 切换模式后重新训练与评估：`python ml/train_ncf.py --epochs 30`、`python ml/evaluate.py --epochs 30`，结果写入 `experiments/metrics.json`，在“算法对比”页展示。
- 附加对比数据集：MovieLens 100K（GroupLens 公开数据集，仅用于课程实验对比，文件位于 `data/raw/movielens/`：`u.data`、`u.item`、`u.user`、`u.genre`；如缺失可从 GroupLens 官网下载 `ml-100k.zip` 解压。运行 `python ml/evaluate_movielens.py --epochs 30` 生成 `experiments/metrics_movielens.json`，运行 `python ml/train_ncf_movielens.py --epochs 30` 训练 `models/ncf_movielens.pt` 供在线电影片单的 NCF 列使用。

## 作者

- GitHub：https://github.com/NiuBi66666688
- 邮箱：227110038@qq.com

## 许可

MIT