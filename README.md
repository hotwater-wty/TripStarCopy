# TripStarCopy — 基于 LangChain 1.5 & LangGraph 1.2 的智能旅行规划系统

<p>
  <img src="https://img.shields.io/badge/license-GPL--2.0-orange" alt="GPL-2.0">
  <img src="https://img.shields.io/badge/python-3.12-blue.svg" alt="Python 3.12">
  <img src="https://img.shields.io/badge/LangChain-1.5+-1C3C3C.svg" alt="LangChain">
  <img src="https://img.shields.io/badge/LangGraph-1.2+-2B5B84.svg" alt="LangGraph">
  <img src="https://img.shields.io/badge/FastAPI-0.115+-teal.svg" alt="FastAPI">
  <img src="https://img.shields.io/badge/Vue-3.x-brightgreen.svg" alt="Vue 3">
</p>

> **项目来源与开源声明**：本项目基于开源项目 [1sdv/TripStar](https://github.com/1sdv/TripStar) 进行二次开发与后端架构蒸馏重构。保留了原项目的 Vue 3 交互前端、知识图谱可视化、用户偏好记忆存储等业务基础，并将原基于 `hello-agents` 的后端 AI 底座**全面重构为 LangChain 1.5 + LangGraph 1.2 + MCP 现代架构**。本项目继续遵循原仓库的 **GNU General Public License v2.0 (GPL-2.0)** 开源协议，详见 [LICENSE](LICENSE)。

---

## 核心重构与功能亮点

- **现代 AI 编排底座（LangChain 1.5 + LangGraph 1.2）**：彻底移除旧版 `hello-agents` 依赖与文本正则工具协议，采用 `init_chat_model` 统一模型工厂、原生结构化输出（`with_structured_output`）与 LangGraph `StateGraph` 显式编排。
- **双层真并发规划**：多城市行程通过 LangGraph `Send` API 动态扇出并行处理；单城内部通过 `asyncio.gather` 并发拉取景点、天气与酒店数据，并由自定义 Reducer 安全汇聚状态。
- **原生 MCP 协议接入**：基于 `langchain-mcp-adapters`（`MultiServerMCPClient`）异步接入高德 `amap-mcp-server`，并附带高德 REST API 兜底与真实数据解析。
- **零 Cookie 多源降级（大幅提升演示可靠性）**：
  - 景点搜索：配置有效小红书 Cookie 时优先提纯真实游记（含避坑/预约贴士）；未配置或触发风控时自动静默降级至高德官方 POI（含精准坐标、评分、参考票价），不再阻断主流程。
  - 景点搜图：优先小红书图源，不可用时自动回退高德 POI 官方实景图并落盘缓存。
- **业务 Skill 渐进式加载（Progressive Disclosure）**：将规划规范拆分为带 YAML Frontmatter 的独立 Markdown Skill（`budget_integrity`、`reservation_check`、`multi_city_transfer`、`i18n_localization`），按本次行程上下文动态装配。
- **显式容错校验回路**：`validate_plan -> repair_plan -> validate_plan` 受限重试回路配合确定性预算总额规整，兼顾现代 API 简洁性与国产/中转模型兼容性。
- **流式进度推送与现代工程实践**：节点通过 `get_stream_writer()` 推送 `custom` 进度流无缝驱动 WebSocket 进度条；后端全面迁移至 `uv` + `pyproject.toml`（Python 3.12）与 FastAPI `lifespan` 生命周期管理。

---

## 系统与 LangGraph 工作流架构

```mermaid
flowchart TD
    START([START]) --> load_memory["load_memory<br/>加载用户历史偏好"]
    load_memory -->|"dispatch_cities (Send API)"| city_research["city_research (N 城并行)<br/>asyncio.gather(景点多源, 天气MCP, 酒店MCP)"]
    city_research -->|"merge_city_research Reducer"| load_skills["load_skills<br/>按场景装配业务 Skill"]
    load_skills --> plan_trip["plan_trip<br/>with_structured_output(TripPlan)<br/>+ 文本 JSON 降级"]
    plan_trip --> validate_plan["validate_plan<br/>结构与语义校验"]
    validate_plan -->|"通过 / 达重试上限"| postprocess["postprocess<br/>城市补全与预算规整"]
    validate_plan -->|"失败且 retry < 2"| repair_plan["repair_plan<br/>定向 LLM 修复"]
    repair_plan --> validate_plan
    postprocess --> END([END])
```

更详细的架构对比、模块职责与代码精读路线请查阅：
- 📐 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — 总体分层、LangGraph 状态图与新旧架构对比
- 📖 [docs/CODE_WALKTHROUGH.md](docs/CODE_WALKTHROUGH.md) — 按请求链路的 6 站代码精读指南与设计 Q&A

---

## 快速开始（本地开发）

### 环境要求

- Python 3.12（推荐由 `uv` 自动管理）
- [`uv`](https://docs.astral.sh/uv/) 包管理器
- Node.js 18+
- **必填凭据**：
  - 任意兼容 OpenAI 接口格式的大模型 API Key（`LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL_ID`）
  - 高德开放平台 **Web服务** Key（`VITE_AMAP_WEB_KEY`，用于后端 POI/天气/地理编码/官方图）
  - 高德开放平台 **Web端(JS API)** Key 及安全密钥（`VITE_AMAP_WEB_JS_KEY` / `VITE_AMAP_SECURITY_JS_CODE`，用于前端地图渲染）
- **可选增强凭据**：
  - `XHS_COOKIE`（小红书网页端登录态 Cookie；**不填也可完整跑通**，系统会自动走高德官方 POI 与高德实景图兜底）

### 1. 启动后端

```bash
cd backend

# 安装 Python 依赖（自动使用 .python-version 指定的 Python 3.12 创建 .venv）
uv sync

# （可选，如需启用小红书增强取数）安装本地签名 JS 依赖
npm install

# 准备环境变量文件并填入 LLM 与高德 Web 服务 Key
cp .env.example .env

# 启动 FastAPI 服务
uv run uvicorn app.api.main:app --host 0.0.0.0 --port 8000 --reload
```

启动后可访问 `http://localhost:8000/docs` 查看交互式 API 文档。

### 2. 启动前端

```bash
cd frontend
npm install
cp .env.example .env
# 在 frontend/.env 中填入 VITE_AMAP_WEB_JS_KEY 与 VITE_AMAP_SECURITY_JS_CODE
npm run dev
```

打开浏览器访问 `http://localhost:5173`（建议使用 `localhost` 而非 `127.0.0.1`）。

### 3. 运行离线单元测试

全量离线测试无需消耗真实 Token，不依赖外部网络：

```bash
cd backend
uv run python -m unittest discover -s tests -v
```

---

## 项目目录结构

```text
TripStarCopy/
├─ backend/
│  ├─ pyproject.toml                # uv 依赖与项目配置（Python 3.12）
│  ├─ uv.lock                       # 确定性依赖锁文件
│  ├─ app/
│  │  ├─ llm/factory.py             # LangChain 1.5 init_chat_model 统一工厂
│  │  ├─ tools/
│  │  │  ├─ amap_mcp.py             # langchain-mcp-adapters 高德 MCP + REST 降级 + 搜图
│  │  │  └─ attraction_sources.py   # 多源景点策略（小红书可选增强 + 高德保底）
│  │  ├─ skills/                    # 业务 Skill Markdown 与 SkillRegistry 按需加载器
│  │  ├─ graph/                     # LangGraph 状态图（state / nodes / repair / workflow）
│  │  ├─ agents/                    # 对外薄适配层（保持路由契约兼容）
│  │  ├─ services/                  # chat_service / amap_service / xhs_service / knowledge_graph
│  │  ├─ memory/                    # SQLite 权重衰减偏好记忆 + 结构化偏好提取
│  │  ├─ models/schemas.py          # Pydantic 前后端核心数据契约
│  │  └─ api/                       # FastAPI lifespan 入口与 HTTP / WebSocket 路由
│  └─ tests/                        # 离线回归与工作流单测（23 项）
├─ frontend/                        # Vue 3 + TypeScript + 高德 JS API + ECharts 前端
├─ docs/                            # 架构说明书与代码精读指南
├─ LICENSE                          # GNU General Public License v2.0
└─ README.md
```

---

## 致谢与许可证

- 感谢上游开源项目 [1sdv/TripStar](https://github.com/1sdv/TripStar) 提供的前端交互设计、知识图谱可视化与业务原型。
- 本项目遵循 **GNU General Public License v2.0 (GPL-2.0)** 协议发布，详情请参阅 [LICENSE](LICENSE)。
