# TripStar 前端重构 · 接口基线（冻结于 2026-12-18）

快照文件：[`openapi.json`](./openapi.json)（21 paths / 17 schemas，由 `app.openapi()` 生成）。
重构期间前端只使用本文件列出的协议；后端只做"只增不改"的 4 项改动（见文末）。
> 实施状态：4 项改动已落地（提交见 `feat/frontend-redesign`），契约测试位于 `backend/tests/test_redesign_api_contracts.py`。

## 1. 前端消费的端点

| 用途 | 方法 | 路径 | 说明 |
|---|---|---|---|
| 提交规划任务 | POST | `/api/trip/plan` | body = `TripFormData`（+ `user_id`, `language`）→ `{task_id, plan_id, status:"processing", ws_url:"/api/trip/ws/{task_id}", message}` |
| 任务状态轮询 | GET | `/api/trip/status/{task_id}` | processing → `{status, stage, progress, progress_text}`；completed → `{status:"completed", result: TripPlanResponse}`；failed → `{status:"failed", error, request_payload}`；404 表示任务不存在 |
| 任务事件流 | WS | `/api/trip/ws/{task_id}` | 连接后先发快照帧（终态直接关闭），之后每条进度/终态帧：`{task_id, plan_id, status, stage, progress, message, error?, result?}`。终态 `status ∈ {completed, failed}` |
| 历史计划 | GET | `/api/trip/history?limit=8` | `{items: TripHistoryItem[]}`（completed，按 mtime 倒序） |
| 行程问答 | POST | `/api/chat/ask` | body `{message, trip_plan, history:[{role,content}]}` → `{success, reply}`；失败返回 500 `{detail}` |
| 景点图片 | GET | `/api/poi/image?name=&city=` | 成功 200 图片字节；失败 404 `{detail}`。**新前端只用此端点**（不再先调 `/photo`） |
| 运行时配置 | GET / PUT | `/api/settings` | 见 §4 脱敏改动 |

## 2. 核心数据结构（与 `backend/app/models/schemas.py` 对齐）

```ts
type TripPlanResponse = {
  success: boolean
  message: string
  plan_id: string | null
  data: TripPlan | null
  graph_data: KnowledgeGraphData | null
}

type TripPlan = {
  city: string              // 主城市（多城时为 null/首城，展示用 cities）
  cities: string[]          // 全部途经城市
  start_date: string        // YYYY-MM-DD
  end_date: string
  days: DayPlan[]
  weather_info: WeatherInfo[]
  overall_suggestions: string   // "1. …\n2. …" 编号文本
  budget: Budget | null
}

type DayPlan = {
  date: string; day_index: number; city: string
  is_transfer_day: boolean; transfer_info: string | null
  description: string; transportation: string; accommodation: string
  hotel: Hotel | null
  attractions: Attraction[]
  meals: Meal[]             // type: 早餐/午餐/晚餐/小吃（后端实际回中文，也可能为 breakfast/lunch/dinner/snack）
}

type Attraction = {
  name; address; location:{longitude,latitude}
  visit_duration: number    // 分钟
  description; category?
  rating?: number | null    // 实测恒为 null
  photos: string[]          // 实测恒为空
  poi_id: string; image_url: string | null
  ticket_price: number
  reservation_required: boolean
  reservation_tips: string
}
```

说明：
- `TripHistoryItem = {plan_id, task_id, city, cities, start_date, end_date, travel_days, updated_at, overall_suggestions}`；`city` 在多城时已是 `"西安 → 成都"`。
- `graph_data` 为 ECharts 结构 `{nodes:[{id,name,category,symbolSize,itemStyle,value}], edges:[{source,target,label}], categories:[{name}]}`；节点 `category` 为中文分类索引（城市/日程/景点/酒店/餐饮/天气/预算/偏好/建议），节点 `value` 为 `a | b | c` 文本。第一阶段保持原样消费。
- 天气不含降水概率 / 湿度字段 → **新前端不展示这两项**（删除现有伪造规则）。
- 失败帧的 `request_payload` 前端不使用。

## 3. 前端重构后的取数约定

- 结果页唯一入口：`/result/:planId` → `GET /api/trip/status/{planId}`（完成则直接取 `result`，processing 则订阅 WS）。**移除 sessionStorage 作为数据源**。
- 运行中任务恢复：首页路由带 `?planning=<task_id>`（提交成功后 `router.replace`，刷新后按 `status → ws` 续订）。
- 规划提交：`POST /api/trip/plan` → 拿 `ws_url` 后订阅 WS 获取进度与结果。

## 4. 后端只增不改的 4 项改动

1. `PUT /api/trip/{plan_id}`：保存编辑后的 `TripPlan`（校验 plan 存在且 completed：404 / 409；原子写任务 JSON 并重建 `graph_data`；返回 `TripPlanUpdateResponse` = `{success, message, plan_id, updated_at, result?: TripPlanResponse}`）。前端保存失败时保留输入并提示失败，不提示成功。
2. `/api/poi/image?name=&city=`：缓存键统一为 `(name, city)`，`/photo` 成功结果写入同一缓存；`/image` 与 `/photo` 共享查图链路（修复 OI-02）。
3. `/api/settings`：GET 不再回传完整密钥/Cookie，改为 `has_xxx: boolean` + `xxx_hint`（尾 4 位）+ 明文字段（`google_maps_proxy` / `openai_base_url` / `openai_model`）；PUT 只接受显式提交的字段（`exclude_unset`），空字符串视为清除，掩码值忽略。
4. `POST /api/trip/plan` 与 `GET /api/trip/status/{task_id}` 补 `response_model`（`TripTaskCreated` / `TripTaskStatusResponse`），由 `openapi.json` 生成前端类型。

> 不阻塞项（先不动）：`graph_data` 结构、`city`/`cities` 双字段、`/trip/status` 旧客户端标注、`request_payload`、小红书 Cookie、后端托管 `frontend/dist`、FastAPI 旧写法。
