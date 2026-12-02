---
name: i18n-localization
description: 仅当用户选择非中文输出语言（如 en/ja/ko 等）时加载，确保 JSON 字段值完整本地化而键名保持契约一致。
when: non_zh
priority: 40
---

# 多语言输出本地化规范

## 强制要求
1. **Key 严格不变**：所有 JSON 字段键名（如 `city`, `days`, `attractions`, `meals`, `budget`, `overall_suggestions`）以及枚举值 `meals[].type`（`breakfast` / `lunch` / `dinner`）必须保持英文原样，严禁翻译键名。
2. **展示文案完整翻译**：`description`、`overall_suggestions`、`transfer_info`、`attractions[].name/address/description/reservation_tips`、`hotel.name/address/price_range/distance/type`、`meals[].name/description` 以及 `weather_info[].day_weather/night_weather/wind_direction` 全部使用目标语言自然表达。
3. **数值字段保持纯数字**：不要在价格或温度字段中混入货币符号或温度单位。
