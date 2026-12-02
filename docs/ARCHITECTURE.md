# TripStar 后端架构说明书（LangChain 1.5 + LangGraph 1.2 蒸馏重构版）

> 本文档面向**架构总览与反向学习**，梳理重构后的整体分层、LangGraph 状态图拓扑、关键工程决策以及与旧版 `hello-agents` 架构的对比。

---

## 1. 重构前后核心对比

| 维度 | 旧版架构（`hello-agents`） | 新版架构（LangChain 1.5 + LangGraph 1.2） |
|---|---|---|
| **AI 底座依赖** | `hello-agents` 教学框架 + 三处散落的裸 `httpx`/OpenAI 调用 | 统一基于 `langchain>=1.5.2`（`init_chat_model`）+ `langgraph>=1.2.25` |
| **工具协议** | 提示词硬拼 `[TOOL_CALL:amap_maps_weather:city=北京]` 正则派发 + 同步阻塞 `MCPTool` | `langchain-mcp-adapters`（`MultiServerMCPClient`）原生异步接入 `amap-mcp-server`，并附高德 REST 自动降级 |
| **执行并发度** | 文档声称并发，实际代码按城市与步骤全串行 `for` 循环 | **双层真并发**：城市维度用 LangGraph `Send` API 扇出；单城内部用 `asyncio.gather` 并发拉取景点/天气/酒店 |
| **结构化输出与容错** | `SimpleAgent` 吐纯文本 → 300 行隐式清洗/修复 | 优先 `with_structured_output(TripPlan, method="function_calling")`，异常时经 LangGraph **条件边显式路由**至 `repair_plan` 修复节点（受 `max_retries` 保护） |
| **进度推送** | 手动透传 `progress_callback` 回调 | 节点内 `get_stream_writer()` 写入 `custom` 流，外层 `astream(stream_mode=["custom", "values"])` 驱动 WebSocket |
| **小红书可靠性** | 强依赖 `.env` 中易过期/易风控（300011）的 `XHS_COOKIE`，失效即整单崩溃 | **多源策略 + 静默降级**：有效 Cookie 时走小红书增强；无 Cookie 或被风控时自动降级至高德官方 POI（含精准坐标与官方实景图） |
| **Prompt 可维护性** | 100+ 行大杂烩静态字符串 `PLANNER_AGENT_PROMPT` | 拆分为带 YAML Frontmatter 的独立业务 Skill Markdown，由 `SkillRegistry` 按请求场景按需装配 |
| **代码组织** | `trip_planner_agent.py` 1134 行单体类 | 清晰分层：`llm/`、`tools/`、`skills/`、`graph/`、`services/`、`memory/`、`api/` |

---

## 2. 系统总体分层架构

```mermaid
flowchart LR
    FE["Vue 3 前端<br/>(契约零改动)"] <-->|"HTTP / WebSocket"| API["FastAPI 路由层<br/>api/routes/*"]
    API --> Adapter["薄适配层<br/>agents/trip_planner_agent.py"]
    Adapter --> Graph["LangGraph 规划引擎<br/>app/graph/"]
    API --> Chat["伴游问答<br/>services/chat_service.py"]
    API --> MapSvc["高德同步服务<br/>services/amap_service.py"]

    Graph --> LLM["统一 LLM 工厂<br/>llm/factory.py<br/>(init_chat_model)"]
    Graph --> Tools["工具与多源层<br/>tools/amap_mcp.py<br/>tools/attraction_sources.py"]
    Graph --> Skills["业务 Skill 系统<br/>skills/loader.py + *.md"]
    Graph --> Mem["偏好记忆库<br/>memory/ (SQLite 衰减)"]

    Chat --> LLM
    Mem --> LLM
    Tools --> MCP["高德 MCP Server<br/>(uvx amap-mcp-server)"]
    Tools --> AmapREST["高德 REST API<br/>(零 Cookie 保底 + 搜图)"]
    Tools -.->|"可选增强"| XHS["小红书原生抓取<br/>(有有效 Cookie 时启用)"]
```

---

## 3. LangGraph 核心状态图（`app/graph/workflow.py`）

```mermaid
flowchart TD
    START([START]) --> load_memory["load_memory<br/>加载用户历史偏好"]
    load_memory -->|"dispatch_cities (Send API)"| city_research["city_research (N 城并行)<br/>asyncio.gather(景点多源, 天气MCP, 酒店MCP)"]
    city_research -->|"merge_city_research Reducer 汇聚"| load_skills["load_skills<br/>按场景激活业务 Skill"]
    load_skills --> plan_trip["plan_trip<br/>with_structured_output(TripPlan)<br/>失败降级文本 JSON"]
    plan_trip --> validate_plan["validate_plan<br/>结构与语义校验"]
    validate_plan -->|"通过 / 达重试上限"| postprocess["postprocess<br/>补全城市与预算总额规整"]
    validate_plan -->|"失败且 retry < max_retries"| repair_plan["repair_plan<br/>定向 LLM 修复"]
    repair_plan --> validate_plan
    postprocess --> END([END])
```

### 为什么这样设计图结构？
1. **Workflow 与 Agent 的清晰边界**：景点搜集、天气查询、酒店查询是确定性步骤，不需要浪费 LLM 去决定“要不要查天气”。用 LangGraph 节点 + `Send` 并发比硬套 ReAct 循环更快、更稳、更省 Token。
2. **并行安全的状态合并**：多城市并发调研不能直接覆盖同一个字段，因此 `city_research` 使用自定义 Reducer `merge_city_research`，`warnings` 使用 `Annotated[List[str], operator.add]`。
3. **显式可控的容错回路**：结构化输出在弱模型/长行程下可能截断或漏字段，通过 `validate_plan -> repair_plan -> validate_plan` 形成显式有限循环（`max_retries=2`），既提高成功率又杜绝死循环。
4. **前后端解耦的进度推送**：图节点不持有 WebSocket 对象，只往 `get_stream_writer()` 推送 `{stage, message, progress}`；上层消费 `custom` 流转发给前端，测试与业务彻底解耦。

---

## 4. 关键工程设计亮点

### 4.1 统一 LLM 工厂（`app/llm/factory.py`）
- 使用 LangChain 1.5 标准入口 `init_chat_model(..., model_provider="openai")`，固定 `model_provider="openai"` 避免国产模型/火山方舟 `ep-xxxx` 接入点无法自动推断厂商。
- 显式传入 `httpx.Client(trust_env=False)` 与 `httpx.AsyncClient(trust_env=False)` 隔离系统代理。
- 采用**工厂函数而非全局可变单例**：不同节点按需传入独立 `temperature` / `timeout` / `max_tokens`（如规划阶段 180s、伴游问答 120s），同时实时读取 `get_settings()` 天然支持前端设置页热更新。

### 4.2 多源景点与搜图降级（`app/tools/`）
- **景点调研**：`XHS_COOKIE` 有效时优先用小红书游记提纯；未配置或遇 300011 风控时静默降级至高德官方 POI（含经纬度、评分、参考票价），保证零 Cookie 场景 100% 可用。
- **景点搜图**：`/api/poi/image` 与 `/api/poi/photo` 优先小红书缓存/直链，失败自动回退高德 POI 官方图片并落盘缓存。

### 4.3 业务 Skill 渐进式装配（`app/skills/`）
- 每个 Skill 是独立 Markdown（含 YAML Frontmatter：`name`, `description`, `when`, `priority`）。
- 区分常驻规范（`budget-integrity`、`reservation-check`）与按条件激活规范（`multi-city-transfer` 仅多城加载、`i18n-localization` 仅非中文加载），避免单城中文请求白白塞入无关指令。
- `SkillRegistry.create_load_skill_tool()` 同步演示了如何把同一套 Skill 目录暴露为 LangChain `@tool` 供自主 Agent 按需拉取。
