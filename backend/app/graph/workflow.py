"""LangGraph 旅行规划状态图编排入口

图拓扑：
START -> load_memory -> [Send("city_research") * N] -> load_skills
      -> plan_trip -> validate_plan --(失败且可重试)--> repair_plan -> validate_plan
                                     \\--(通过/达上限)--> postprocess -> END
"""

from __future__ import annotations

import asyncio
from typing import Any, Awaitable, Callable, Optional

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from ..models.schemas import TripPlan, TripRequest
from .nodes import (
    city_research_node,
    dispatch_cities,
    load_memory_node,
    load_skills_node,
    plan_trip_node,
    postprocess_node,
    repair_plan_node,
    route_after_validation,
    validate_plan_node,
)
from .state import TripGraphState

ProgressCallback = Callable[[str, str, int], Awaitable[None] | None]


def build_trip_planner_graph() -> CompiledStateGraph:
    """构建并编译旅行规划 LangGraph StateGraph。"""
    builder = StateGraph(TripGraphState)

    builder.add_node("load_memory", load_memory_node)
    builder.add_node("city_research", city_research_node)
    builder.add_node("load_skills", load_skills_node)
    builder.add_node("plan_trip", plan_trip_node)
    builder.add_node("validate_plan", validate_plan_node)
    builder.add_node("repair_plan", repair_plan_node)
    builder.add_node("postprocess", postprocess_node)

    builder.add_edge(START, "load_memory")
    # 动态扇出：单城与多城统一由 Send API 并行派发
    builder.add_conditional_edges("load_memory", dispatch_cities, ["city_research"])
    # 扇入汇聚：全部并行城市调研完成后统一进入 Skill 装配与行程规划
    builder.add_edge("city_research", "load_skills")
    builder.add_edge("load_skills", "plan_trip")
    builder.add_edge("plan_trip", "validate_plan")
    builder.add_conditional_edges(
        "validate_plan",
        route_after_validation,
        {
            "postprocess": "postprocess",
            "repair_plan": "repair_plan",
        },
    )
    builder.add_edge("repair_plan", "validate_plan")
    builder.add_edge("postprocess", END)

    return builder.compile()


async def _forward_progress(
    callback: Optional[ProgressCallback],
    stage: str,
    message: str,
    progress: int,
) -> None:
    if callback is None:
        return
    result = callback(stage, message, progress)
    if asyncio.iscoroutine(result):
        await result


async def run_trip_planning_graph(
    request: TripRequest,
    *,
    progress_callback: Optional[ProgressCallback] = None,
    graph: Optional[CompiledStateGraph] = None,
    max_retries: int = 2,
) -> TripPlan:
    """执行 LangGraph 状态图，并将 custom 进度流无缝转发给上层 WebSocket 回调。"""
    compiled = graph or build_trip_planner_graph()
    initial_state: TripGraphState = {
        "request": request,
        "memory_snippet": "",
        "city_research": {},
        "warnings": [],
        "active_skills": [],
        "skills_prompt": "",
        "planner_raw_output": "",
        "trip_plan": None,
        "validation_errors": [],
        "retry_count": 0,
        "max_retries": max_retries,
    }

    final_state: dict[str, Any] = {}
    async for mode, chunk in compiled.astream(
        initial_state,
        stream_mode=["custom", "values"],
    ):
        if mode == "custom" and isinstance(chunk, dict):
            await _forward_progress(
                progress_callback,
                str(chunk.get("stage", "processing")),
                str(chunk.get("message", "")),
                int(chunk.get("progress", 0)),
            )
        elif mode == "values" and isinstance(chunk, dict):
            final_state = chunk

    trip_plan = final_state.get("trip_plan")
    if not isinstance(trip_plan, TripPlan):
        raise RuntimeError("LangGraph 执行完毕但未产出有效的 TripPlan")
    return trip_plan
