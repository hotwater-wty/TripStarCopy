"""LangGraph 核心旅行规划状态定义与并行安全 Reducer"""

from __future__ import annotations

import operator
from typing import Annotated, Any, Dict, List, Optional, TypedDict

from ..models.schemas import TripPlan, TripRequest


def merge_city_research(
    left: Optional[Dict[str, Dict[str, Any]]],
    right: Optional[Dict[str, Dict[str, Any]]],
) -> Dict[str, Dict[str, Any]]:
    """并行城市调研节点的字典合并 Reducer（确保多城市 Send 扇出不互相覆盖）。"""
    merged: Dict[str, Dict[str, Any]] = dict(left or {})
    if right:
        merged.update(right)
    return merged


class CityResearchData(TypedDict):
    """单个城市调研汇聚产物。"""

    city: str
    attractions: str
    attraction_source: str
    weather: str
    hotels: str


class CityDispatchPayload(TypedDict):
    """Send API 派发给单城调研节点的任务载荷。"""

    city: str
    city_index: int
    total_cities: int
    accommodation: str
    preferences: List[str]
    language: str


class TripGraphState(TypedDict, total=False):
    """旅行规划主图全局状态（LangGraph StateGraph Schema）。"""

    # 输入
    request: TripRequest

    # 上下文搜集阶段
    memory_snippet: str
    city_research: Annotated[Dict[str, CityResearchData], merge_city_research]
    warnings: Annotated[List[str], operator.add]

    # 业务 Skill 装载阶段
    active_skills: List[str]
    skills_prompt: str

    # 行程规划与容错校验阶段
    planner_raw_output: str
    trip_plan: Optional[TripPlan]
    validation_errors: List[str]
    retry_count: int
    max_retries: int
