"""LangGraph 旅行规划工作流节点集合

节点拆分原则（单一职责 + 原生异步）：
1. load_memory_node     : 按配置开关召回用户历史旅行偏好
2. dispatch_cities      : 通过 Send API 按城市动态扇出并行调研
3. city_research_node   : 单城内部 asyncio.gather 真并发（景点多源 + 高德 MCP 天气 + 高德 MCP 酒店）
4. load_skills_node     : 基于请求上下文动态筛选并装配业务 Skill
5. plan_trip_node       : 调用 LangChain 1.x ChatModel（优先 with_structured_output，降级纯文本 JSON）
6. validate_plan_node   : 校验结构与关键语义，决定直通后处理或进入修复回路
7. repair_plan_node     : 定向修复不合法/截断的行程数据（受 max_retries 上限保护）
8. postprocess_node     : 补全城市字段与预算一致性规整
"""

from __future__ import annotations

import asyncio
import json
import os
from typing import Any, Dict, List, Literal

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.config import get_stream_writer
from langgraph.types import Send

from ..llm import extract_text_content, get_chat_model
from ..models.schemas import TripPlan, TripRequest
from ..skills import get_skill_registry
from ..tools import (
    amap_rest_search_poi_raw,
    amap_rest_weather,
    call_amap_mcp_tool,
    fetch_city_attractions,
)
from .repair import (
    normalize_trip_plan,
    parse_trip_plan_from_text,
    validate_trip_plan_semantics,
)
from .state import CityDispatchPayload, CityResearchData, TripGraphState

PLANNER_BASE_SYSTEM_PROMPT = """你是资深旅行规划专家「旅途星辰 Planner」。
你的任务是综合每个城市的真实景点、天气预报、酒店候选以及用户偏好，生成一份可直接执行的旅行计划。

输出字段契约（严格匹配 TripPlan 模型）：
- city: 首个城市名称（兼容字段）
- cities: 所有途经城市名称列表
- start_date / end_date: YYYY-MM-DD
- days: 每日行程列表，每天包含 date、day_index（从0开始）、city、is_transfer_day、transfer_info、
  description、transportation、accommodation、hotel（含 name/address/location/price_range/rating/distance/type/estimated_cost）、
  attractions（含 name/address/location/visit_duration/description/category/ticket_price/reservation_required/reservation_tips）、
  meals（含 breakfast/lunch/dinner 三餐，每餐含 type/name/description/estimated_cost）
- weather_info: 覆盖行程每一天，每条含 date/city/day_weather/night_weather/day_temp/night_temp/wind_direction/wind_power
- overall_suggestions: 实用总体出行建议
- budget: total_attractions / total_hotels / total_meals / total_transportation / total_inter_city_transport / total
"""

_LANG_NAMES = {
    "en": "English",
    "ja": "Japanese",
    "ko": "Korean",
    "fr": "French",
    "de": "German",
    "es": "Spanish",
}


def _emit_progress(stage: str, message: str, progress: int) -> None:
    """向 LangGraph custom 流推送进度事件（在无 stream 上下文时安全静默）。"""
    try:
        writer = get_stream_writer()
        writer({"stage": stage, "message": message, "progress": progress})
    except Exception:
        pass


# ==================== 1. 记忆加载节点 ====================


async def load_memory_node(state: TripGraphState) -> Dict[str, Any]:
    """按 ENABLE_USER_MEMORY 开关加载用户历史偏好。"""
    request = state["request"]
    memory_snippet = ""

    if os.getenv("ENABLE_USER_MEMORY", "false").lower() == "true":
        user_id = (getattr(request, "user_id", "") or "").strip()
        if user_id:
            try:
                from ..memory import MemoryManager

                memory_snippet = await MemoryManager.get_instance().build_prompt_snippet(user_id)
            except Exception as err:
                print(f"⚠️  [LoadMemory] 加载用户历史偏好失败: {err}")

    return {"memory_snippet": memory_snippet}


# ==================== 2. 多城市扇出路由（Send API） ====================


def dispatch_cities(state: TripGraphState) -> List[Send]:
    """将请求中的每个城市派发为独立的并行 city_research 节点。"""
    request = state["request"]
    cities = request.cities
    total = len(cities)
    lang = (getattr(request, "language", "zh") or "zh").strip().lower().split("-")[0]

    sends: List[Send] = []
    for idx, city_stay in enumerate(cities):
        payload: CityDispatchPayload = {
            "city": city_stay.city,
            "city_index": idx,
            "total_cities": total,
            "accommodation": request.accommodation,
            "preferences": list(request.preferences or []),
            "language": lang,
        }
        sends.append(Send("city_research", payload))
    return sends


# ==================== 3. 单城市真并发调研节点 ====================


async def _fetch_city_weather(city: str) -> str:
    """优先调用高德 MCP `maps_weather`，失败时自动降级高德天气 REST。"""
    clean_city = city.split("-")[-1].strip()
    try:
        mcp_result = await call_amap_mcp_tool("maps_weather", {"city": clean_city})
        if mcp_result and "error" not in mcp_result.lower():
            return mcp_result
    except Exception as err:
        print(f"⚠️  [Weather] {city} 高德 MCP 查询失败，降级高德 REST: {err}")

    try:
        forecasts = await asyncio.to_thread(amap_rest_weather, clean_city)
        if forecasts:
            lines = [
                f"{w.date}: 白天{w.day_weather} {w.day_temp}°C, 夜间{w.night_weather} {w.night_temp}°C, "
                f"{w.wind_direction}风 {w.wind_power}"
                for w in forecasts
            ]
            return "\n".join(lines)
    except Exception as rest_err:
        print(f"⚠️  [Weather] {city} 高德 REST 也失败: {rest_err}")

    return f"暂未获取到 {city} 实时天气，请基于该季节气候常识给出保守预报。"


async def _fetch_city_hotels(city: str, accommodation: str) -> str:
    """优先调用高德 MCP `maps_text_search`，失败时自动降级高德 POI REST。"""
    clean_city = city.split("-")[-1].strip()
    keywords = f"{accommodation} 酒店" if accommodation and "酒店" not in accommodation else (accommodation or "酒店")
    try:
        mcp_result = await call_amap_mcp_tool(
            "maps_text_search",
            {"keywords": keywords, "city": clean_city, "citylimit": "true"},
        )
        if mcp_result and "error" not in mcp_result.lower():
            return mcp_result
    except Exception as err:
        print(f"⚠️  [Hotel] {city} 高德 MCP 搜索失败，降级高德 REST: {err}")

    try:
        pois = await asyncio.to_thread(
            amap_rest_search_poi_raw,
            keywords,
            clean_city,
            citylimit=True,
            offset=8,
            extensions="all",
        )
        if pois:
            lines = []
            for p in pois:
                biz = p.get("biz_ext") if isinstance(p.get("biz_ext"), dict) else {}
                loc = str(p.get("location") or "")
                lines.append(
                    json.dumps(
                        {
                            "name": p.get("name", ""),
                            "address": p.get("address", ""),
                            "location": loc,
                            "rating": biz.get("rating", ""),
                            "cost": biz.get("cost", ""),
                            "type": p.get("type", ""),
                        },
                        ensure_ascii=False,
                    )
                )
            return "\n".join(lines)
    except Exception as rest_err:
        print(f"⚠️  [Hotel] {city} 高德 REST 也失败: {rest_err}")

    return f"暂未获取到 {city} 酒店实时列表，请结合当地热门商圈推荐符合「{accommodation}」预算的常见酒店。"


async def city_research_node(payload: CityDispatchPayload) -> Dict[str, Any]:
    """单城市并发调研节点：同时执行景点多源检索、高德天气、高德酒店三项 I/O 任务。"""
    city = payload["city"]
    idx = payload["city_index"]
    total = payload["total_cities"]
    label = f" ({idx + 1}/{total})" if total > 1 else ""
    base_progress = int(15 + (idx / max(total, 1)) * 50)

    _emit_progress(
        "attraction_search",
        f"正在并行搜集 {city} 的景点、天气与酒店信息...{label}",
        base_progress,
    )

    attraction_res, weather_text, hotel_text = await asyncio.gather(
        fetch_city_attractions(city, payload["preferences"], payload["language"]),
        _fetch_city_weather(city),
        _fetch_city_hotels(city, payload["accommodation"]),
    )

    done_progress = min(70, base_progress + max(int(50 / max(total, 1)), 12))
    _emit_progress(
        "hotel_search",
        f"已完成 {city} 调研（景点源: {attraction_res.source.upper()}）{label}",
        done_progress,
    )

    research: CityResearchData = {
        "city": city,
        "attractions": attraction_res.summary_text,
        "attraction_source": attraction_res.source,
        "weather": weather_text,
        "hotels": hotel_text,
    }
    return {
        "city_research": {city: research},
        "warnings": attraction_res.warnings,
    }


# ==================== 4. 业务 Skill 装配节点 ====================


async def load_skills_node(state: TripGraphState) -> Dict[str, Any]:
    """按请求特征动态筛选业务 Skill 并生成 Prompt 注入片段。"""
    request = state["request"]
    registry = get_skill_registry()
    selected = registry.select_for_request(request)
    skill_names = [s.name for s in selected]
    skills_prompt = registry.render_prompt_section(selected)
    print(f"🧩 [Skills] 已激活业务 Skill: {skill_names}")
    return {
        "active_skills": skill_names,
        "skills_prompt": skills_prompt,
    }


# ==================== 5. 行程规划主节点 ====================


def _build_planner_messages(state: TripGraphState) -> List[Any]:
    """组装规划节点的 System + Human 消息。"""
    request = state["request"]
    cities = request.cities
    is_multi_city = len(cities) > 1
    city_research = state.get("city_research") or {}
    memory_snippet = state.get("memory_snippet") or ""
    skills_prompt = state.get("skills_prompt") or ""

    system_content = PLANNER_BASE_SYSTEM_PROMPT
    if skills_prompt:
        system_content = f"{system_content}\n\n{skills_prompt}"

    if is_multi_city:
        day_offset = 0
        lines = []
        for cs in cities:
            lines.append(
                f"- {cs.city}: 停留 {cs.days} 天（第 {day_offset + 1} 天 ~ 第 {day_offset + cs.days} 天）"
            )
            day_offset += cs.days
        cities_desc = "\n".join(lines)
        title = f"跨城市旅行计划（{' → '.join(cs.city for cs in cities)}）"
    else:
        cities_desc = f"- {cities[0].city}: {cities[0].days} 天"
        title = f"{cities[0].city} 的 {request.travel_days} 天旅行计划"

    user_parts = [
        f"请根据以下调研数据生成 {title}：",
        "",
        "## 基本信息",
        f"- 途经城市及天数分配:\n{cities_desc}",
        f"- 总天数: {request.travel_days} 天（严格生成 {request.travel_days} 个 day 对象）",
        f"- 日期范围: {request.start_date} 至 {request.end_date}",
        f"- 交通方式: {request.transportation}",
        f"- 住宿偏好: {request.accommodation}",
        f"- 兴趣偏好: {', '.join(request.preferences) if request.preferences else '无'}",
    ]

    if memory_snippet:
        user_parts.append(
            f"\n{memory_snippet}\n请在景点选择、餐饮、住宿与行程节奏中充分体现以上历史偏好。"
        )

    user_parts.append("\n## 各城市调研数据")
    for cs in cities:
        data = city_research.get(cs.city, {})
        user_parts.append(
            f"\n### {cs.city}（停留 {cs.days} 天，景点来源: {data.get('attraction_source', 'unknown')}）\n"
            f"**景点候选:**\n{data.get('attractions', '无')}\n\n"
            f"**天气预报:**\n{data.get('weather', '无')}\n\n"
            f"**酒店候选:**\n{data.get('hotels', '无')}"
        )

    if request.free_text_input:
        user_parts.append(f"\n## 用户额外要求\n{request.free_text_input}")

    lang = (getattr(request, "language", "zh") or "zh").strip().lower().split("-")[0]
    if lang != "zh":
        target_lang = _LANG_NAMES.get(lang, lang)
        user_parts.append(
            f"\n## 目标输出语言\n请严格使用 {target_lang} 填写所有展示文案（JSON 键名与 meal.type 枚举保持英文不变）。"
        )

    return [
        SystemMessage(content=system_content),
        HumanMessage(content="\n".join(user_parts)),
    ]


async def _invoke_text_json_with_retry(llm, messages: List[Any]) -> str:
    """纯文本 JSON 降级路径（带单次超时重试）。"""
    json_messages = [
        messages[0],
        HumanMessage(
            content=(
                f"{messages[1].content}\n\n"
                "请仅输出一个严格合法的 JSON 对象（直接以 `{` 开头、`}` 结尾），不要附带任何解释性文字。"
            )
        ),
    ]
    try:
        resp = await llm.ainvoke(json_messages)
        return extract_text_content(resp)
    except Exception as exc:
        err_text = str(exc).lower()
        if "timeout" not in err_text and "timed out" not in err_text:
            raise
        print("⚠️  [Planner] 首次生成超时，追加保守兜底要求重试一次...")
        retry_messages = [
            json_messages[0],
            HumanMessage(
                content=(
                    f"{json_messages[1].content}\n\n"
                    "补充：若部分辅助信息不足，请用保守可执行的建议补齐，但务必输出完整合法 JSON。"
                )
            ),
        ]
        resp = await llm.ainvoke(retry_messages)
        return extract_text_content(resp)


async def plan_trip_node(state: TripGraphState) -> Dict[str, Any]:
    """核心规划节点：优先 LangChain with_structured_output(TripPlan)，不兼容时降级文本 JSON + 容错解析。"""
    request = state["request"]
    label = "正在生成多城市行程计划..." if len(request.cities) > 1 else "正在生成旅行计划..."
    _emit_progress("planning", label, 80)

    timeout = int(os.getenv("TRIP_PLANNER_TIMEOUT", "180"))
    llm = get_chat_model(temperature=0.2, timeout=timeout)
    messages = _build_planner_messages(state)

    # 路径 A：优先使用原生结构化输出（function_calling 兼容性最优）
    try:
        structured_llm = llm.with_structured_output(
            TripPlan,
            method="function_calling",
        )
        plan = await structured_llm.ainvoke(messages)
        if isinstance(plan, TripPlan):
            print("✅ [Planner] 通过 with_structured_output(TripPlan) 直接生成合法行程")
            return {
                "trip_plan": plan,
                "planner_raw_output": plan.model_dump_json(ensure_ascii=False),
                "validation_errors": [],
            }
    except Exception as struct_err:
        print(f"⚠️  [Planner] with_structured_output 失败，降级为纯文本 JSON 容错路径: {struct_err}")

    # 路径 B：文本 JSON + 本地多轮容错解析
    raw_text = await _invoke_text_json_with_retry(llm, messages)
    try:
        plan = parse_trip_plan_from_text(raw_text)
        return {
            "trip_plan": plan,
            "planner_raw_output": raw_text,
            "validation_errors": [],
        }
    except Exception as parse_err:
        print(f"⚠️  [Planner] 文本 JSON 解析失败，交由校验与修复回路处理: {parse_err}")
        return {
            "trip_plan": None,
            "planner_raw_output": raw_text,
            "validation_errors": [str(parse_err)],
        }


# ==================== 6. 校验与条件路由 ====================


async def validate_plan_node(state: TripGraphState) -> Dict[str, Any]:
    """校验 TripPlan 结构与业务语义。"""
    plan = state.get("trip_plan")
    if plan is None:
        errors = list(state.get("validation_errors") or ["未产出有效的 TripPlan 对象"])
        return {"validation_errors": errors}

    semantic_errors = validate_trip_plan_semantics(plan, state["request"])
    return {"validation_errors": semantic_errors}


def route_after_validation(
    state: TripGraphState,
) -> Literal["postprocess", "repair_plan"]:
    """条件边：校验通过直达 postprocess；否则在 retry_count < max_retries 时进入 repair_plan。"""
    errors = state.get("validation_errors") or []
    plan = state.get("trip_plan")
    retry_count = int(state.get("retry_count", 0))
    max_retries = int(state.get("max_retries", 2))

    if plan is not None and not errors:
        return "postprocess"
    if retry_count < max_retries:
        return "repair_plan"
    return "postprocess"


# ==================== 7. 定向修复节点 ====================


async def repair_plan_node(state: TripGraphState) -> Dict[str, Any]:
    """针对截断 JSON 或语义缺失，让 LLM 执行一次定向修复并重新解析。"""
    retry_count = int(state.get("retry_count", 0)) + 1
    errors = state.get("validation_errors") or []
    raw_output = state.get("planner_raw_output") or ""
    request = state["request"]

    _emit_progress(
        "planning",
        f"检测到行程结构待完善，正在执行第 {retry_count} 次自动修复...",
        min(90, 84 + retry_count * 3),
    )

    timeout = int(os.getenv("TRIP_PLANNER_TIMEOUT", "180"))
    llm = get_chat_model(temperature=0.0, timeout=timeout)

    snippet = raw_output if len(raw_output) <= 6000 else f"{raw_output[:1500]}\n...(省略中间)...\n{raw_output[-4000:]}"
    repair_prompt = (
        f"上一轮生成的旅行计划存在以下问题：\n- "
        + "\n- ".join(errors)
        + f"\n\n请基于原始需求（城市: {[c.city for c in request.cities]}，共 {request.travel_days} 天，"
        f"日期 {request.start_date} ~ {request.end_date}）修复并补全为完整合法的 TripPlan JSON。\n"
        "严格要求：所有价格/预算/温度必须是纯数字；只输出单个合法 JSON 对象，不要解释文字。\n\n"
        f"待修复内容：\n{snippet}"
    )

    try:
        resp = await llm.ainvoke([HumanMessage(content=repair_prompt)])
        repaired_text = extract_text_content(resp)
        repaired_plan = parse_trip_plan_from_text(repaired_text)
        return {
            "trip_plan": repaired_plan,
            "planner_raw_output": repaired_text,
            "retry_count": retry_count,
            "validation_errors": [],
        }
    except Exception as err:
        print(f"⚠️  [Repair] 第 {retry_count} 次修复仍失败: {err}")
        return {
            "retry_count": retry_count,
            "validation_errors": [f"第 {retry_count} 次修复失败: {err}"],
        }


# ==================== 8. 后处理规整节点 ====================


async def postprocess_node(state: TripGraphState) -> Dict[str, Any]:
    """最终补全城市元信息与预算汇总一致性；若彻底失败则抛出明确异常。"""
    plan = state.get("trip_plan")
    if plan is None:
        errors = state.get("validation_errors") or ["行程生成失败"]
        raise RuntimeError(f"旅行计划生成失败: {'; '.join(errors)}")

    normalized = normalize_trip_plan(plan, state["request"])
    _emit_progress("planning", "行程结构校验与预算规整完成", 92)
    return {"trip_plan": normalized}
