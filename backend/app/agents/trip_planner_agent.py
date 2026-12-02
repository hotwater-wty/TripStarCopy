"""旅行规划器对外适配层（基于 LangGraph StateGraph）

说明：
- 核心编排已蒸馏重构至 `app/graph/`（state.py / nodes.py / repair.py / workflow.py）。
- 本模块保留 `MultiAgentTripPlanner`、`get_trip_planner_agent()` 与 `reset_trip_planner_agent()`
  的既有契约，确保 `api/routes/trip.py` 与 `api/routes/settings.py` 无需修改即可平滑切换。
"""

from __future__ import annotations

import types
from typing import Awaitable, Callable, Optional

from ..graph import build_trip_planner_graph, run_trip_planning_graph
from ..models.schemas import TripPlan, TripRequest


class MultiAgentTripPlanner:
    """LangGraph 旅行规划系统薄封装（对外接口与旧版 100% 兼容）。"""

    def __init__(self) -> None:
        self.graph = build_trip_planner_graph()
        # 保留 /api/trip/health 所需的兼容属性
        self.planner_agent = types.SimpleNamespace(name="LangGraph 旅行规划图 (TripStar)")
        self.weather_agent = types.SimpleNamespace(
            list_tools=lambda: ["maps_weather", "amap_rest_weather"]
        )
        self.hotel_agent = types.SimpleNamespace(
            list_tools=lambda: ["maps_text_search", "amap_rest_search_poi"]
        )
        print("✅ LangGraph 旅行规划图初始化成功")

    async def plan_trip(
        self,
        request: TripRequest,
        progress_callback: Optional[Callable[[str, str, int], Awaitable[None] | None]] = None,
    ) -> TripPlan:
        """执行 LangGraph 旅行规划工作流，返回强类型 TripPlan。"""
        city_names = [cs.city for cs in request.cities]
        print(f"\n{'=' * 60}")
        print("🚀 [LangGraph] 开始执行旅行规划状态图...")
        print(f"   途经城市: {' → '.join(city_names)}")
        print(f"   日期: {request.start_date} 至 {request.end_date} ({request.travel_days}天)")
        print(f"   偏好: {', '.join(request.preferences) if request.preferences else '无'}")
        print(f"{'=' * 60}\n")

        try:
            trip_plan = await run_trip_planning_graph(
                request,
                progress_callback=progress_callback,
                graph=self.graph,
            )
            print("✅ [LangGraph] 旅行计划生成完成!")
            return trip_plan
        except Exception as e:
            print(f"❌ [LangGraph] 生成旅行计划失败: {e}")
            raise RuntimeError(f"旅行计划生成失败: {e}") from e


_planner_instance: Optional[MultiAgentTripPlanner] = None


def get_trip_planner_agent() -> MultiAgentTripPlanner:
    """获取旅行规划器实例（单例模式）。"""
    global _planner_instance
    if _planner_instance is None:
        _planner_instance = MultiAgentTripPlanner()
    return _planner_instance


def reset_trip_planner_agent() -> None:
    """重置旅行规划器实例（用于运行时配置更新后热生效）。"""
    global _planner_instance
    _planner_instance = None
