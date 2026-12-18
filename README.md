# TripStar · 旅途星辰 — 基于 LangChain 1.5 & LangGraph 1.2 的智能旅行规划系统

<p>
  <img src="https://img.shields.io/badge/license-GPL--2.0-orange" alt="GPL-2.0">
  <img src="https://img.shields.io/badge/python-3.12-blue.svg" alt="Python 3.12">
  <img src="https://img.shields.io/badge/LangChain-1.5+-1C3C3C.svg" alt="LangChain">
  <img src="https://img.shields.io/badge/LangGraph-1.2+-2B5B84.svg" alt="LangGraph">
  <img src="https://img.shields.io/badge/FastAPI-0.115+-teal.svg" alt="FastAPI">
  <img src="https://img.shields.io/badge/Vue-3.x-brightgreen.svg" alt="Vue 3">
  <img src="https://img.shields.io/badge/antd-4.x-1677ff.svg" alt="ant-design-vue 4">
</p>

> **项目来源与开源声明**：本项目基于开源项目 [1sdv/TripStar](https://github.com/1sdv/TripStar) 二次开发。后端 AI 底座已完整重构为 **LangChain 1.5 + LangGraph 1.2 + MCP**（uv 管理依赖）；前端在 2026-12 完成面向桌面端的整体重设计（「夜行时刻表 / 出发单」暗色 + 橙色强调风格，antd v4 深色主题，三语 zh / ja / en）。本项目继续遵循 **GNU General Public License v2.0 (GPL-2.0)**，详见 [LICENSE](LICENSE)。

---

## 功能亮点

### 前端（桌面端，1280 基准宽度）

- **首页「出发单」**：多城市（最多 5 城、每城 1–15 天、总计 ≤ 30 天）、出发日期联动返程日期、交通/住宿风格分段选择、旅行兴趣与特殊需求；完整表单校验并自动滚动聚焦；提交后在同一面板显示 4 步规划进度，刷新页面可通过 `?planning=<task_id>` 续等；下方为历史计划列表（一键进入结果页）。
- **结果页 `/result/:planId`**：只通过后端任务状态接口取数（不再依赖 sessionStorage），包含六个区块：
  - **行程概览**：天数 / 景点 / 预估总费用（分类占比条）/ 天气四张指标卡，按天切换的路线站点轨道，行前建议编号解析与展开；
  - **每日行程**：天数切换、当日概述、景点时间线（照片失败自动降级为「印章版面」占位）、餐饮与住宿；
  - **预算明细**：分类总览、类型筛选与排序、行内改价（门票 / 酒店 / 餐饮 / 交通均摊）、移除条目进入「待选项」并可随时复原；
  - **景点地图**：高德 JS API 2.0 暗色地图（标记编号「天-站」、驾车 / 步行路线规划、直线兜底）；若在设置中填写 Google Maps API Key 则优先 Google Maps，失败或超时自动降级高德；
  - **天气信息**：逐日白天 / 夜间天气与气温、风向风力（只展示后端真实字段）；
  - **知识图谱**：ECharts 力导向图，分类图例筛选、悬停高亮邻接关系、拖拽与重置视图。
- **编辑模式**：顶栏「编辑行程」进入；每日行程可上移 / 下移 / 删除景点，预算可改价与删除；「保存修改」通过 `PUT /api/trip/{plan_id}` 持久化并重建图谱，「取消编辑」恢复进入前的整单快照。
- **AI 行程问答抽屉**：基于当前行程回答门票、适老性、餐厅等问题，带快捷提问与对话历史。
- **运行时配置弹窗**：修改 LLM（Base URL / 模型 / API Key）、高德、Google Maps、小红书 Cookie 等；密钥只显示「是否已配置 + 尾号」，不回传浏览器；支持单独清除。也可直接修改本地浏览器使用的后端地址与高德 JS Key。
- **导出攻略**：一键将当前行程排版为长图 PNG 下载（html2canvas）。
- **其他**：语言切换中文 / 日本語 / English；侧栏 Plan ID 一键复制；未知或加载失败的计划有独立状态页。
- 说明：当前为**桌面端设计基准（≥ 1180px）**，移动端尺寸适配暂缓后续迭代。

### 后端（LangChain 1.5 + LangGraph 1.2 + MCP）

- **现代 AI 编排底座**：`init_chat_model` 统一模型工厂、原生结构化输出（`with_structured_output`）与 LangGraph `StateGraph` 显式编排。
- **双层真并发规划**：多城市通过 LangGraph `Send` API 动态扇出；单城内部通过 `asyncio.gather` 并发拉取景点、天气与酒店。
- **原生 MCP 接入**：`langchain-mcp-adapters`（`MultiServerMCPClient`）异步接入高德 `amap-mcp-server`，并附高德 REST 兜底。
- **零 Cookie 多源降级**：小红书 Cookie 有效时优先提纯真实游记；未配置或触发风控时自动静默降级至高德官方 POI 与实景图。
- **业务 Skill 渐进式加载**：`budget_integrity`、`reservation_check`、`multi_city_transfer`、`i18n_localization` 按请求条件装配。
- **显式容错校验回路**：`validate_plan -> repair_plan -> validate_plan` 受限重试 + 确定性预算规整。
- **实时进度**：节点通过 `get_stream_writer()` 推送进度事件，经 WebSocket 驱动前端进度面板；任务与结果落盘至 `backend/data/trip_tasks/`。
- **运行时配置**：`GET /api/settings` 返回脱敏视图（`has_*` + 尾四位提示），`PUT /api/settings` 只提交显式字段，空串表示清除；页面修改即时生效。
- **生产托管**：`frontend/dist` 存在时 FastAPI 直接托管前端静态资源与 SPA 路由回退。

---

## 系统架构

```mermaid
flowchart LR
    FE["Vue 3 + antd v4 前端<br/>(/ 首页 · /result/:planId)"] <-->|"HTTP / WebSocket"| API["FastAPI 路由层<br/>api/routes/*"]
    API --> Adapter["薄适配层<br/>agents/trip_planner_agent.py"]
    Adapter --> Graph["LangGraph 规划引擎<br/>app/graph/"]
    API --> Chat["行程问答<br/>services/chat_service.py"]
    API --> MapSvc["高德同步服务<br/>services/amap_service.py"]
    API --> Settings["运行时配置（脱敏）<br/>config.py + routes/settings.py"]

    Graph --> LLM["统一 LLM 工厂<br/>llm/factory.py (init_chat_model)"]
    Graph --> Tools["工具与多源层<br/>tools/amap_mcp.py · attraction_sources.py"]
    Graph --> Skills["业务 Skill 系统<br/>skills/loader.py"]
    Graph --> Mem["偏好记忆库<br/>memory/ (可选, SQLite 衰减)"]

    Tools --> MCP["高德 MCP Server<br/>(uvx amap-mcp-server)"]
    Tools --> AmapREST["高德 REST API<br/>(零 Cookie 保底 + 搜图缓存)"]
    Tools -.->|可选增强| XHS["小红书原生抓取"]
```

详细架构、状态图与代码精读见下方「文档索引」。

---

## 快速开始（本地开发 / 演示）

### 环境要求

- Python 3.12（`backend/.python-version` 已指定，依赖由 `uv` 管理）
- Node.js 18+ 与 `npm`
- 必填凭据（写入 `backend/.env` 与 `frontend/.env`，或启动后在页面右上角「设置」中填写）：
  - 任意兼容 OpenAI 格式的大模型 API Key（`OPENAI_API_KEY` / `OPENAI_BASE_URL` / `OPENAI_MODEL`，兼容旧名 `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL_ID`）
  - 高德开放平台 **Web 服务 Key**（`VITE_AMAP_WEB_KEY`，后端 POI / 天气 / 地理编码 / 官方图）
  - 高德开放平台 **Web 端（JS API）Key** 与安全密钥（`VITE_AMAP_WEB_JS_KEY` / `VITE_AMAP_SECURITY_JS_CODE`，前端地图渲染）
- 可选增强：`XHS_COOKIE`（小红书 Cookie，不填也能跑通）、`GOOGLE_MAPS_API_KEY` / `GOOGLE_MAPS_PROXY`

### 1. 配置环境变量

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
# 按文件内注释填入真实的 LLM / 高德 Key（.env 已被 .gitignore 忽略，不会提交）
```

### 2. 一键启动 / 自检 / 停止（推荐）

所有脚本统一在 `scripts/`，说明见 [scripts/README.md](scripts/README.md)：

```bash
# 启动前后端（后台运行，自动准备 backend/.venv 与 frontend/node_modules，并执行自检）
./scripts/start.sh

# 跳过启动后自检 / 强制重启
./scripts/start.sh --no-check
./scripts/start.sh --restart

# 单独运行只读自检；加 --with-llm 会额外发 1 次真实问答
./scripts/check.sh
./scripts/check.sh --with-llm

# 停止前后端并核验端口释放
./scripts/stop.sh
```

- 前端：<http://localhost:5173>（建议使用 `localhost` 而非 `127.0.0.1`）
- 后端 API 文档：<http://localhost:8000/docs>
- 运行日志与 PID：`.run/backend.log`、`.run/frontend.log`（已忽略）

### 3. 手动启动（可选）

```bash
# 后端
cd backend
uv sync
uv run uvicorn app.api.main:app --host 0.0.0.0 --port 8000 --reload

# 前端
cd frontend
npm install
npm run dev
```

### 4. 离线单元测试与前端构建

```bash
# 后端离线单测（不消耗真实 Token、不依赖外网，包含 23 项原有测试 + 7 项重设计接口契约测试）
cd backend
uv run python -m unittest discover -s tests -v

# 前端类型检查 + 生产构建
cd frontend
npm run build
```

### 5. Docker 部署（可选）

镜像内先用 Node 构建 `frontend/dist`，再由 Python 3.12 后端直接托管（单 worker gunicorn + uvicorn），容器入口脚本为 `scripts/container-entrypoint.sh`：

```bash
cp .env.example .env   # 根目录 compose 变量模板：填好模型与高德/小红书配置
docker compose up -d --build
# 访问 http://localhost:7860
```

---

## 目录结构

```text
TripStarCopy/
├─ backend/                          # FastAPI + LangChain 1.5 + LangGraph 1.2（Python 3.12 / uv）
│  ├─ pyproject.toml / uv.lock       # 后端依赖与锁文件
│  ├─ .env.example                   # 后端环境变量模板
│  ├─ app/
│  │  ├─ config.py                   # 配置与运行时设置（脱敏视图 / 持久化）
│  │  ├─ llm/factory.py              # init_chat_model 统一工厂
│  │  ├─ tools/                      # 高德 MCP + REST、小红书可选增强、多源景点与搜图
│  │  ├─ skills/                     # 业务 Skill Markdown 与加载器
│  │  ├─ graph/                      # LangGraph 状态图（state / nodes / repair / workflow）
│  │  ├─ agents/                     # 对外薄适配层
│  │  ├─ services/                   # chat / amap / google maps / xhs / 知识图谱
│  │  ├─ memory/                     # 偏好记忆（SQLite 衰减）
│  │  ├─ models/schemas.py           # 前后端核心 Pydantic 契约
│  │  └─ api/                        # FastAPI lifespan 入口与 routes/*
│  ├─ tests/                         # 离线单元测试（含重设计契约测试）
│  └─ data/                          # 运行期数据：trip_tasks（历史计划）、photo_cache（已忽略）
├─ frontend/                         # Vue 3 + TypeScript + antd v4 + 高德 JS + ECharts
│  ├─ .env.example                   # 前端环境变量模板
│  ├─ index.html / vite.config.ts
│  └─ src/
│     ├─ main.ts / App.vue           # 路由（/ 与 /result/:planId）与 antd 深色主题
│     ├─ styles/tokens.css           # 设计 token 与全局样式（暗色 + 橙色强调）
│     ├─ services/api.ts             # 单一 API 层（HTTP + WebSocket）
│     ├─ types/index.ts              # 与后端 schema 对齐的类型
│     ├─ i18n/locales/{zh,ja,en}.json
│     ├─ components/                 # TopBar / SettingsModal / AIChatDrawer / PhotoPlate / WeatherIcon
│     │  └─ result/                  # 结果页六大区块组件
│     ├─ views/HomeView.vue          # 首页「出发单」+ 历史计划
│     ├─ views/ResultView.vue        # 结果页（取数 / 编辑保存 / 侧栏导航）
│     └─ utils/                      # format / budget / export（PNG 攻略导出）
├─ scripts/                          # 全部运维脚本（说明见 scripts/README.md）
│  ├─ start.sh / stop.sh / check.sh
│  ├─ container-entrypoint.sh        # Docker 镜像入口
│  └─ README.md
├─ docs/
│  ├─ ARCHITECTURE.md                # 后端架构说明书（分层、状态图、设计亮点、接口边界）
│  ├─ CODE_WALKTHROUGH.md            # 后端代码精读指南
│  └─ redesign/                      # 前端重设计资料
│     ├─ baseline/api-contract.md    # 冻结接口基线与 4 项只增改动
│     ├─ baseline/openapi.json       # 基线 OpenAPI 快照
│     └─ mockups/                    # 首页 / 概览 / 每日行程视觉稿与截图
├─ Dockerfile / docker-compose.yaml / .dockerignore / .env.example
├─ .gitignore / .gitattributes / .github/pull_request_template.md
├─ LICENSE（GPL-2.0）
└─ README.md
```

---

## 接口速览

完整契约与数据结构见 [docs/redesign/baseline/api-contract.md](docs/redesign/baseline/api-contract.md)，运行时可访问 `/docs` 或 `/redoc`。前端仅使用以下端点：

| 用途 | 方法与路径 | 说明 |
|---|---|---|
| 提交规划任务 | `POST /api/trip/plan` | body 为 `TripFormData`（含 `cities`、`language`、`user_id`）→ `{task_id, plan_id, status:"processing", ws_url, message}` |
| 任务事件流 | `WS /api/trip/ws/{task_id}` | 连接即发快照帧；进度帧 `{stage, progress, message}`；终态帧 `completed/failed` |
| 查询任务状态 | `GET /api/trip/status/{task_id}` | completed → `result: TripPlanResponse`；processing → 进度；failed → `error`；404 表示不存在 |
| 保存行程编辑 | `PUT /api/trip/{plan_id}` | body `{plan: TripPlan}`；仅 completed 任务可保存（404 / 409）；原子落盘并重建 `graph_data`，返回 `{success, plan_id, updated_at, result}` |
| 历史计划 | `GET /api/trip/history?limit=8` | `{items: TripHistoryItem[]}`，按更新时间倒序 |
| 行程问答 | `POST /api/chat/ask` | `{message, trip_plan, history}` → `{success, reply}` |
| 景点图片 | `GET /api/poi/image?name=&city=` | 统一缓存键为 `(name, city)`，小红书 → 高德官方图兜底；成功 200，失败 404 |
| 运行时配置 | `GET / PUT /api/settings` | GET 脱敏（`has_*` / `*_hint`）；PUT 仅提交显式字段，空串清除 |
| 其他 | `/health`、`/api/trip/health`、`/api/map/*`、`/api/poi/{detail,search,photo}`、`/api/memory/*` | 健康检查、地图服务、POI 兼容接口与偏好记忆管理 |

---

## 文档索引

- [scripts/README.md](scripts/README.md) — 运维脚本说明与常用命令
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — 后端架构：分层、LangGraph 状态图、设计亮点、前后端接口边界
- [docs/CODE_WALKTHROUGH.md](docs/CODE_WALKTHROUGH.md) — 后端代码精读路线（6 站）与设计 Q&A
- [docs/redesign/baseline/api-contract.md](docs/redesign/baseline/api-contract.md) — 前端重设计冻结接口基线、数据结构与 4 项只增改动
- [docs/redesign/mockups/](docs/redesign/mockups/) — 首页 / 行程概览 / 每日行程视觉稿与截图

---

## 致谢与许可证

- 感谢上游开源项目 [1sdv/TripStar](https://github.com/1sdv/TripStar) 提供的原型与业务基础。
- 本项目遵循 **GNU General Public License v2.0 (GPL-2.0)** 协议发布，详情请参阅 [LICENSE](LICENSE)。
