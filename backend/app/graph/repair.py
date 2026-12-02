"""结构化输出容错解析与语义校验模块

职责：
1. 从文本响应中提取并清洗 LLM 输出的 JSON（处理 markdown 代码块、注释、全角标点、
   算术表达式、未转义内嵌引号以及 max_tokens 截断括号补齐）。
2. 对生成的 TripPlan 执行业务语义校验与预算一致性规整。
"""

from __future__ import annotations

import json
import re
from typing import List, Tuple

from ..models.schemas import Budget, TripPlan, TripRequest


def extract_json_block(response: str) -> str:
    """从模型文本输出中提取 JSON 主体片段。"""
    if "```json" in response:
        start = response.find("```json") + 7
        end = response.find("```", start)
        return response[start:].strip() if (end == -1 or end <= start) else response[start:end].strip()
    if "```" in response:
        start = response.find("```") + 3
        end = response.find("```", start)
        return response[start:].strip() if (end == -1 or end <= start) else response[start:end].strip()
    if "{" in response:
        start = response.find("{")
        end = response.rfind("}")
        return response[start : end + 1] if end > start else response[start:]
    raise ValueError("响应中未找到 JSON 对象")


def sanitize_json_str(json_str: str) -> str:
    """清理 LLM 输出中常见的非标准 JSON 污染。"""
    s = re.sub(r"^```(?:json)?\s*", "", json_str.strip())
    s = re.sub(r"```\s*$", "", s.strip())
    # 去 JS 注释
    s = re.sub(r"//[^\n]*", "", s)
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.DOTALL)
    # 去控制字符
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", s)
    # 去尾部多余逗号
    s = re.sub(r",\s*([\]\}])", r"\1", s)
    # 中文标点规整（中文双引号转单引号，避免破坏字符串边界）
    s = s.replace("\u201c", "'").replace("\u201d", "'")
    s = s.replace("\u2018", "'").replace("\u2019", "'")
    s = s.replace("\uff1a", ":").replace("\uff0c", ",")

    # 修复算术表达式数值字段（如 "total_attractions": 30+60=90 -> 90）
    def _fix_expr(match: re.Match[str]) -> str:
        expr = match.group(1).strip()
        if "=" in expr:
            return match.group(0).replace(match.group(1), expr.split("=")[-1].strip())
        try:
            val = eval(expr, {"__builtins__": {}}, {})  # noqa: S307 - 受限于纯数字算式正则
            return match.group(0).replace(match.group(1), str(int(val)))
        except Exception:
            return match.group(0)

    s = re.sub(r":\s*(\d+(?:\s*[+\-*/]\s*\d+)+(?:\s*=\s*\d+)?)", _fix_expr, s)
    return s


def fix_unescaped_quotes(json_str: str) -> str:
    """修复 JSON 字符串值内部未转义的双引号。"""
    result: List[str] = []
    in_string = False
    escape_next = False
    length = len(json_str)

    for i, ch in enumerate(json_str):
        if escape_next:
            result.append(ch)
            escape_next = False
            continue
        if ch == "\\" and in_string:
            escape_next = True
            result.append(ch)
            continue
        if ch == '"':
            if not in_string:
                in_string = True
                result.append(ch)
            else:
                rest = json_str[i + 1 :].lstrip()
                if not rest or rest[0] in (",", "}", "]", ":"):
                    in_string = False
                    result.append(ch)
                else:
                    result.append("'")
        else:
            result.append(ch)
    return "".join(result)


def repair_truncated_json(json_str: str) -> str:
    """修复因 max_tokens 截断导致的未闭合 JSON。"""
    s = json_str.rstrip()
    if not s:
        return s

    # 1. 闭合未终止的字符串
    in_str = False
    escape = False
    for ch in s:
        if escape:
            escape = False
            continue
        if ch == "\\":
            escape = True
            continue
        if ch == '"':
            in_str = not in_str
    if in_str:
        s = s.rstrip("\\") + '"'

    # 2. 剥离尾部非法碎片与悬挂逗号
    for _ in range(10):
        stripped = s.rstrip()
        if not stripped:
            break
        if stripped[-1] in ("}", "]", '"', "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "e", "l"):
            break
        s = stripped[:-1]
    s = re.sub(r",\s*$", "", s)

    # 3. 用括号栈逆序补齐缺失闭合符号
    stack: List[str] = []
    in_str = False
    escape = False
    for ch in s:
        if escape:
            escape = False
            continue
        if ch == "\\" and in_str:
            escape = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if in_str:
            continue
        if ch in ("{", "["):
            stack.append(ch)
        elif ch == "}" and stack and stack[-1] == "{":
            stack.pop()
        elif ch == "]" and stack and stack[-1] == "[":
            stack.pop()

    if stack:
        closing = "".join("]" if c == "[" else "}" for c in reversed(stack))
        s = f"{s}\n{closing}"
    return s


def parse_trip_plan_from_text(raw_text: str) -> TripPlan:
    """多轮本地容错流水线：将 LLM 文本解析并校验为强类型 TripPlan。"""
    extracted = extract_json_block(raw_text)
    cleaned = sanitize_json_str(extracted)

    candidates: List[Tuple[str, str]] = [
        ("基础清理", cleaned),
        ("修复未转义引号", fix_unescaped_quotes(cleaned)),
    ]

    truncated = repair_truncated_json(cleaned)
    if truncated != cleaned:
        candidates.append(("截断补齐", truncated))
        candidates.append(("截断+引号修复", fix_unescaped_quotes(truncated)))

    match = re.search(r"\{[\s\S]*\}", cleaned)
    if match:
        brutal = fix_unescaped_quotes(sanitize_json_str(match.group()))
        candidates.append(("正则提取", brutal))
        brutal_trunc = repair_truncated_json(brutal)
        if brutal_trunc != brutal:
            candidates.append(("正则+截断补齐", brutal_trunc))

    last_error: Exception = ValueError("未知 JSON 解析错误")
    for label, candidate in candidates:
        try:
            data = json.loads(candidate)
            plan = TripPlan(**data)
            if label != "基础清理":
                print(f"✅ [Repair] JSON 通过「{label}」解析成功")
            return plan
        except Exception as exc:
            last_error = exc

    raise ValueError(f"行程 JSON 解析失败: {last_error}") from last_error


def validate_trip_plan_semantics(plan: TripPlan, request: TripRequest) -> List[str]:
    """对已解析的 TripPlan 执行关键业务语义校验，返回错误描述列表（空即通过）。"""
    errors: List[str] = []
    if not plan.days:
        errors.append("days 列表为空，未生成每日行程")
        return errors

    if len(plan.days) != request.travel_days:
        errors.append(
            f"行程天数不匹配：请求 {request.travel_days} 天，实际生成 {len(plan.days)} 天"
        )

    for idx, day in enumerate(plan.days):
        if not day.attractions:
            errors.append(f"第 {idx + 1} 天缺少景点安排")
        if not day.meals:
            errors.append(f"第 {idx + 1} 天缺少餐饮安排")

    return errors


def normalize_trip_plan(plan: TripPlan, request: TripRequest) -> TripPlan:
    """后处理规整：补全城市元信息并保证预算汇总总额与各项明细一致。"""
    city_names = [cs.city for cs in request.cities]
    if not plan.cities:
        plan.cities = city_names
    if not plan.city and city_names:
        plan.city = city_names[0]

    # 单城市自动补全每日 city；多城市按天数分配兜底补全缺失的 day.city
    if len(city_names) == 1:
        for day in plan.days:
            if not day.city:
                day.city = city_names[0]
    else:
        expected_day_cities: List[str] = []
        for cs in request.cities:
            expected_day_cities.extend([cs.city] * cs.days)
        for idx, day in enumerate(plan.days):
            if not day.city and idx < len(expected_day_cities):
                day.city = expected_day_cities[idx]

    # 确定性兜底与总额对齐，确保前端预算面板不会因模型算错加法而显示矛盾
    attractions_sum = sum(
        int(a.ticket_price or 0) for d in plan.days for a in d.attractions
    )
    hotels_sum = sum(int(d.hotel.estimated_cost or 0) for d in plan.days if d.hotel)
    meals_sum = sum(int(m.estimated_cost or 0) for d in plan.days for m in d.meals)

    if plan.budget is None:
        plan.budget = Budget(
            total_attractions=attractions_sum,
            total_hotels=hotels_sum,
            total_meals=meals_sum,
            total_transportation=0,
            total_inter_city_transport=0,
            total=attractions_sum + hotels_sum + meals_sum,
        )
    else:
        if plan.budget.total_attractions == 0 and attractions_sum > 0:
            plan.budget.total_attractions = attractions_sum
        if plan.budget.total_hotels == 0 and hotels_sum > 0:
            plan.budget.total_hotels = hotels_sum
        if plan.budget.total_meals == 0 and meals_sum > 0:
            plan.budget.total_meals = meals_sum
        plan.budget.total = (
            plan.budget.total_attractions
            + plan.budget.total_hotels
            + plan.budget.total_meals
            + plan.budget.total_transportation
            + plan.budget.total_inter_city_transport
        )

    return plan
