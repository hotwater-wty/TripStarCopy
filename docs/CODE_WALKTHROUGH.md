# TripStar 后端代码精读指南（从成品反向学透 LangChain 1.5 + LangGraph 1.2）

> 建议阅读顺序：**不要一上来通读全部文件**，沿着「一次旅行规划请求从进来到出去」的真实执行顺序，花 30~45 分钟按下面 6 站精读即可吃透整套架构。

---

## 第 1 站：统一模型入口 —— `backend/app/llm/factory.py`

**先看什么**：`get_llm_config()` 和 `get_chat_model()`。

**重点学这 3 个实战细节**：
1. **`init_chat_model(..., model_provider="openai")`**：与你在 `hm-insurance` 学到的现代 LangChain 1.x 写法完全一致，但因为 TripStar 面向任意 OpenAI 兼容网关（火山方舟 `ep-xxxx`、DeepSeek、中转站等），必须显式固定 `model_provider="openai"` 防止推断厂商失败。
2. **为什么是工厂函数而不是全局单例？**
   - 行程规划需要 `temperature=0.2, timeout=180`，伴游问答需要 `temperature=0.7, max_tokens=1024`。
   - `httpx.AsyncClient` 绑定在事件循环上，全局缓存容易在单元测试或多次 `asyncio.run` 中触发 `Event loop is closed`。
   - 工厂每次实时读 `get_settings()`，前端设置页改完 Key 后无需重启服务直接热生效。
3. **`trust_env=False` 与代理清理**：本地开着系统代理时，请求国内模型或高德 API 很容易被代理截胡导致 502/超时，这是生产项目里非常高频的暗坑。

---

## 第 2 站：两个最轻量的 LangChain 落地案例

看完工厂后，先看两处最容易消化的业务调用，建立手感：

1. **异步对话消息组装** —— `backend/app/services/chat_service.py`
   - 看 `build_chat_messages()` 如何把前端历史记录转成标准 `SystemMessage` / `HumanMessage` / `AIMessage`。
   - 看 `await llm.ainvoke(messages)` + `extract_text_content(response)`。
2. **结构化输出 + 降级模式** —— `backend/app/memory/preference_extractor.py`
   - 看 `PreferenceExtractionResult` 为什么要在 `List[ExtractedPreferenceItem]` 外再包一层 Pydantic `BaseModel`（OpenAI 结构化输出顶层必须是 JSON Object，不能是裸数组）。
   - 看 `_invoke_with_fallback()`：先用 `llm.with_structured_output(..., method="function_calling")`，若中转模型不支持工具调用，再平滑降级为纯文本 JSON 解析。

---

## 第 3 站：MCP 异步工具层与多源降级 —— `backend/app/tools/`

1. **`backend/app/tools/amap_mcp.py`**
   - 看 `create_amap_mcp_client()` 和 `get_amap_mcp_tools()`：如何使用 **`langchain-mcp-adapters`** 的 `MultiServerMCPClient` 通过 `stdio` 启动 `uvx amap-mcp-server`，并直接拿到标准 LangChain `BaseTool` 列表。
   - 看 `_mcp_lock`（`asyncio.Lock`）防止多城市并发时重复拉起多个 MCP 发现握手。
   - 下半部分的高德 REST 封装既作为 MCP 不可用时的兜底，也补齐了原项目 `amap_service.py` 中长期留空的 `# TODO` 真实数据解析，并新增高德 POI 官方图片下载缓存。
2. **`backend/app/tools/attraction_sources.py`**
   - 看 `fetch_city_attractions()`：一个典型的**策略模式 + 熔断降级**。有有效 `XHS_COOKIE` 走小红书；未配置或遇风控报错时记录 `warnings` 并自动降级至高德官方 POI，确保主流程零中断。

---

## 第 4 站：业务 Skill 怎么写、怎么进 Workflow —— `backend/app/skills/`

1. **看写法**：打开 `multi_city_transfer.md` 和 `reservation_check.md`。
   - 好的业务 Skill 不是长篇说明书，而是**高密度可执行规则 + 明确正反例 + 适用条件（YAML Frontmatter）**。
2. **看加载器**：打开 `backend/app/skills/loader.py`。
   - **模式一（主流程采用：确定性条件注入）**：`select_for_request(request)` 根据是否多城市、是否非中文动态挑选 Skill，再由 `render_prompt_section()` 注入规划 System Prompt——**零额外大模型往返、最省 Token、最可控**。
   - **模式二（拓展参考：Agent 自主拉取）**：`build_catalog_summary()` + `create_load_skill_tool()` 展示了在开放式 ReAct Agent 里如何做渐进式披露（System Prompt 只放目录，模型按需调用 `load_skill` 工具）。

---

## 第 5 站：核心重头戏 —— LangGraph 状态图 `backend/app/graph/`

按以下 4 个文件顺序读，你会彻底串联起 LangGraph 最核心的 5 个概念：

| 文件 | 对应的 LangGraph 核心概念 | 重点看哪一段 |
|---|---|---|
| `state.py` | **State Schema & Reducer** | `merge_city_research` 与 `Annotated[List[str], operator.add]` —— 理解为什么并行分支必须定义 Reducer |
| `nodes.py` | **Send 扇出 / 并发节点 / Stream Writer / 条件路由** | `dispatch_cities`（`Send`）、`city_research_node`（`asyncio.gather`）、`_emit_progress`（`get_stream_writer`）、`route_after_validation`（条件边） |
| `repair.py` | **确定性后处理 vs LLM 修复分工** | `normalize_trip_plan()` 用纯代码保证预算加总 100% 精确，不把简单算术交给 LLM 重试 |
| `workflow.py` | **StateGraph 编译与双流消费** | `build_trip_planner_graph()` 的节点/边注册；`run_trip_planning_graph()` 中 `astream(..., stream_mode=["custom", "values"])` 同时消费实时进度与最终状态 |

---

## 第 6 站：怎么用离线测试验证整张图 —— `backend/tests/test_langgraph_workflow.py`

运行命令：
```bash
cd backend
uv run python -m unittest discover -s tests -v
```
重点看 `LangGraphWorkflowTests` 里的两个用例：
- `test_multi_city_parallel_fanout_and_progress_stream`：不花一分钱 Token，验证多城市 `Send` 并行扇出、Reducer 合并、多城 Skill 激活以及 `custom` 进度流。
- `test_broken_output_routes_through_repair_loop_and_recovers`：人为构造第一次损坏输出，验证图状态准确触发 `validate_plan -> repair_plan -> validate_plan -> postprocess` 修复回路。

---

## 常见深挖问题 Q&A（复盘 / 答辩速查）

**Q1：为什么天气和酒店节点没有做成 ReAct Agent，而是做成确定性节点调用 MCP Tool？**
> 在 Agent 工程里，**凡是确定一定会执行的步骤，优先用确定性工作流节点（Workflow Node）而不是让 LLM 自主循环决策（ReAct）**。每个城市都必然要查天气和酒店，做成并发节点直接调高德 MCP 工具，省掉了两轮无意义的 LLM 工具选择耗时与 Token 成本，也彻底消除了模型漏调工具或参数拼错的风险。

**Q2：既然有了 `with_structured_output(TripPlan)`，为什么还要保留 `repair_plan` 节点？**
> `TripPlan` 是一个 4 层嵌套的大型 Schema，不同 OpenAI 兼容网关（尤其是国产/中转模型）对 `function_calling` / `json_schema` 的支持程度参差不齐，长行程时还可能出现 `max_tokens` 截断。将 `with_structured_output` 作为首选路径、将文本 JSON 清洗 + LangGraph 有上限修复回路作为保底，是兼顾现代 API 简洁性与生产环境鲁棒性的工程折中。

**Q3：小红书 Cookie 失效时系统如何保证不崩溃？**
> 通过 `app/tools/attraction_sources.py` 的策略降级和 `api/routes/poi.py` 的搜图兜底：小红书退化为“可选增强层”，高德官方 POI（含精准经纬度与官方图床）构成零 Cookie 保底主链路。这样任何人在任何机器上只配高德 Key + 大模型 Key 就能稳定跑通完整体验。

**Q4：如何在不改前端代码的前提下把旧框架彻底替换掉？**
> 严守**契约边界**：保持 `models/schemas.py`、`api/routes/*` 和 WebSocket 进度事件字段完全一致，用 `agents/trip_planner_agent.py` 作为薄适配层将 LangGraph 的 `astream` 映射为原有的 `plan_trip(request, progress_callback)` 接口。这种“绞杀者模式（Strangler Fig）”能把重构风险锁定在后端内部。这一约束保证了后端重构期间旧前端零改动可用；随后 2026-12 的前端重设计也只依赖 4 项向后兼容的增量接口（`PUT /api/trip/{plan_id}`、`/api/poi/image?name=&city=`、`/api/settings` 脱敏、任务响应模型），详见 [ARCHITECTURE.md](ARCHITECTURE.md) §5。

---

> 运行本项目推荐直接使用 `scripts/start.sh`（启动）、`scripts/check.sh`（自检）、`scripts/stop.sh`（停止），详见 [scripts/README.md](../scripts/README.md)；前端结构、设计 token 与结果页说明见 [ARCHITECTURE.md](ARCHITECTURE.md) §6 与 [redesign/baseline/api-contract.md](redesign/baseline/api-contract.md)。
