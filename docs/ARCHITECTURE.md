# TripStar 后端架构说明书（LangChain 1.5 + LangGraph 1.2 蒸馏重构版）

> 本文档面向**架构总览与反向学习**，梳理重构后的整体分层、LangGraph 状态图拓扑、关键工程决策以及与旧版 `hello-agents` 架构的对比；文末附 2026-12 前端重设计后的接口边界与前端概览。运行与脚本说明见仓库根目录 [README.md](../README.md) 与 [scripts/README.md](../scripts/README.md)。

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
    FE["Vue 3 + antd v4 前端<br/>(2026-12 重设计)"] <-->|"HTTP / WebSocket"| API["FastAPI 路由层<br/>api/routes/*"]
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
- **景点搜图**：`/api/poi/image?name=&city=` 与兼容端点 `/api/poi/photo` 共享缓存键 `(name, city)`；优先小红书缓存/直链，失败自动回退高德 POI 官方图片并落盘 `backend/data/photo_cache/`。

### 4.3 业务 Skill 渐进式装配（`app/skills/`）
- 每个 Skill 是独立 Markdown（含 YAML Frontmatter：`name`, `description`, `when`, `priority`）。
- 区分常驻规范（`budget-integrity`、`reservation-check`）与按条件激活规范（`multi-city-transfer` 仅多城加载、`i18n-localization` 仅非中文加载），避免单城中文请求白白塞入无关指令。
- `SkillRegistry.create_load_skill_tool()` 同步演示了如何把同一套 Skill 目录暴露为 LangChain `@tool` 供自主 Agent 按需拉取。

---

## 5. 前后端接口边界与重设计改动（2026-12）

前端重设计只消费 [redesign/baseline/api-contract.md](redesign/baseline/api-contract.md) 冻结的协议，后端仅做 4 项向后兼容的增量改动（旧接口与字段保持不变）：

1. **`PUT /api/trip/{plan_id}`**：保存编辑后的 `TripPlan`。校验任务存在（404）且已完成（409），原子写回任务文件，并按 `request_payload.language` 调用 `build_knowledge_graph` 重建 `graph_data`，返回 `{success, message, plan_id, updated_at, result}`（`result` 为包含新图谱的 `TripPlanResponse`）。
2. **`/api/poi/image?name=&city=`**：`proxy_attraction_image` 增加 `city` 参数，`/image` 与 `/photo` 共享 `(name, city)` 缓存，回退高德官方图并缓存到 `backend/data/photo_cache/`。
3. **`/api/settings` 脱敏**：`get_runtime_settings()` 返回 `has_<key>` + `<key>_hint`（尾四位）与明文字段；`PUT` 路由以 `model_dump(exclude_unset=True)` 只把显式提交的字段交给 `update_runtime_settings()`，空字符串表示清除，回传的掩码值自动忽略。
4. **响应模型补齐**：`POST /api/trip/plan` 与 `GET /api/trip/status/{task_id}` 增加 `response_model`（`TripTaskCreated` / `TripTaskStatusResponse`），由 `app.openapi()` 导出前端类型基线。

对应契约测试：`backend/tests/test_redesign_api_contracts.py`（7 项，离线可跑）。

## 6. 前端重设计概览

- **技术栈**：Vue 3 + TypeScript + Vite 6 + antd v4（`ConfigProvider` 深色主题）+ ECharts + 高德 JS API 2.0（Google Maps 可选优先，失败 6s 自动降级高德）+ html2canvas。
- **路由与入口**：`/`（`HomeView`：出发单表单 + 历史计划）、`/result/:planId`（`ResultView`：取数、编辑保存、侧栏六区块导航）。
- **样式体系**：`frontend/src/styles/tokens.css` 集中维护设计 token 与组件样式（墨蓝底 + 暖纸文字 + 橙色强调；标题 Fraunces / Noto Serif SC，正文 Outfit / PingFang SC）；旧 `global.css`（Paper Kit）与旧视图已移除。
- **取数约定**：`frontend/src/services/api.ts` 为唯一 API 层（axios + WebSocket）；结果页只用 `GET /api/trip/status/{planId}`（completed 直接取 `result`，processing 订阅 WS）；刷新续等使用首页 `?planning=<task_id>`；不再使用 sessionStorage。
- **交互能力**：编辑模式（顶栏统一「保存修改 / 取消编辑」，取消恢复整单快照）、每日行程景点换序 / 删除、预算行内改价与「待选项」复原、AI 问答抽屉、运行时配置弹窗（脱敏）、导出 PNG 攻略、中文 / 日本語 / English 切换。
- **范围说明**：设计基准为桌面端 1280×800（最小宽度 1180px），移动端尺寸适配暂缓。
