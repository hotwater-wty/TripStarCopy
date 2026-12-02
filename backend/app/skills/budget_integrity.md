---
name: budget-integrity
description: 约束行程 JSON 中所有费用、温度与预算汇总字段的数值合法性与计算一致性，防止前端预算面板崩溃。
when: always
priority: 10
---

# 预算与数值一致性规范

## 强制红线
1. **纯数字输出**：`ticket_price`、`estimated_cost` 以及 `budget` 下所有费用字段（`total_attractions`、`total_hotels`、`total_meals`、`total_transportation`、`total_inter_city_transport`、`total`）**必须是纯整数**，严禁携带单位或算术表达式。
   - 正确：`"total_attractions": 324`
   - 错误：`"total_attractions": 30+54+120+120=324` 或 `"total_attractions": "324元"`
2. **温度字段纯数字**：`weather_info` 中的 `day_temp` 和 `night_temp` 必须是整数（不要带 `°C` 或 `℃`）。
3. **总额口径一致**：
   - `total_attractions` = 所有天所有景点 `ticket_price` 之和
   - `total_hotels` = 所有天酒店 `estimated_cost` 之和
   - `total_meals` = 所有天所有餐食 `estimated_cost` 之和
   - `total` = `total_attractions + total_hotels + total_meals + total_transportation + total_inter_city_transport`
4. **结构完整性**：
   - 每天安排 2~3 个景点（城际移动日可减为 1~2 个），路线按同城地理邻近顺序排列，避免折返跑。
   - 每天必须包含 `breakfast` / `lunch` / `dinner` 三餐，并推荐一个具体酒店。
   - **不要填写 `image_url`**，景点图片由前端根据景点名称自动调用图片服务获取。
