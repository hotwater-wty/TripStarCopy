"""回归测试：新版 LangChain 1.5 LLM 工厂的超时透传、代理隔离与规划超时生效。

完全离线：不发起网络请求，不依赖真实 API Key。
"""

from __future__ import annotations

import asyncio
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.graph import nodes as graph_nodes
from app.llm import factory as llm_factory
from app.models.schemas import (
    Attraction,
    Budget,
    DayPlan,
    Hotel,
    Location,
    Meal,
    TripPlan,
    TripRequest,
    WeatherInfo,
)


def _sample_request() -> TripRequest:
    return TripRequest(
        city="北京",
        start_date="2026-05-01",
        end_date="2026-05-01",
        travel_days=1,
        transportation="公共交通",
        accommodation="经济型酒店",
        preferences=["历史文化"],
        language="zh",
    )


def _sample_plan() -> TripPlan:
    return TripPlan(
        city="北京",
        cities=["北京"],
        start_date="2026-05-01",
        end_date="2026-05-01",
        days=[
            DayPlan(
                date="2026-05-01",
                day_index=0,
                city="北京",
                description="中轴线文化一日游",
                transportation="地铁",
                accommodation="经济型酒店",
                hotel=Hotel(name="前门精选酒店", address="前门大街1号", estimated_cost=350),
                attractions=[
                    Attraction(
                        name="故宫博物院",
                        address="景山前街4号",
                        location=Location(longitude=116.397026, latitude=39.918058),
                        visit_duration=180,
                        description="明清皇家宫殿",
                        ticket_price=60,
                        reservation_required=True,
                        reservation_tips="提前通过官方小程序预约",
                    )
                ],
                meals=[
                    Meal(type="breakfast", name="老北京豆汁焦圈", estimated_cost=20),
                    Meal(type="lunch", name="四季民福烤鸭", estimated_cost=120),
                    Meal(type="dinner", name="铜锅涮肉", estimated_cost=100),
                ],
            )
        ],
        weather_info=[
            WeatherInfo(date="2026-05-01", city="北京", day_weather="晴", night_weather="多云", day_temp=24, night_temp=13)
        ],
        overall_suggestions="穿舒适步行鞋",
        budget=Budget(total_attractions=60, total_hotels=350, total_meals=240, total_transportation=30, total=680),
    )


class LLMFactoryTests(unittest.TestCase):
    """验证 init_chat_model 工厂的参数透传、代理隔离与模型 provider 固定。"""

    def test_explicit_timeout_and_proxy_isolation(self) -> None:
        captured = {}

        def _fake_init_chat_model(**kwargs):
            captured.update(kwargs)
            return object()

        with mock.patch.dict(
            os.environ,
            {"HTTP_PROXY": "http://127.0.0.1:7890", "HTTPS_PROXY": "http://127.0.0.1:7890", "LLM_TIMEOUT": "60"},
        ), mock.patch.object(llm_factory, "init_chat_model", side_effect=_fake_init_chat_model):
            llm_factory.get_chat_model(temperature=0.2, timeout=240, max_tokens=1024)

        self.assertEqual(captured["model_provider"], "openai")
        self.assertEqual(captured["timeout"], 240)
        self.assertEqual(captured["temperature"], 0.2)
        self.assertEqual(captured["max_tokens"], 1024)
        self.assertNotIn("HTTP_PROXY", os.environ)
        self.assertNotIn("HTTPS_PROXY", os.environ)
        self.assertFalse(captured["http_client"]._trust_env)
        self.assertFalse(captured["http_async_client"]._trust_env)

    def test_omitting_timeout_uses_env_default(self) -> None:
        captured = {}

        def _fake_init_chat_model(**kwargs):
            captured.update(kwargs)
            return object()

        with mock.patch.dict(os.environ, {"LLM_TIMEOUT": "75"}), mock.patch.object(
            llm_factory, "init_chat_model", side_effect=_fake_init_chat_model
        ):
            llm_factory.get_chat_model()

        self.assertEqual(captured["timeout"], 75)
        self.assertNotIn("max_tokens", captured)


class PlannerNodeTimeoutTests(unittest.TestCase):
    """验证 TRIP_PLANNER_TIMEOUT 环境变量能够传给规划节点的 ChatModel。"""

    def test_trip_planner_timeout_reaches_chat_model(self) -> None:
        seen_timeouts = []
        sample_plan = _sample_plan()

        class _FakeStructuredLLM:
            async def ainvoke(self, messages):
                return sample_plan

        class _FakeChatModel:
            def with_structured_output(self, schema, **kwargs):
                return _FakeStructuredLLM()

        def _fake_get_chat_model(*, temperature=0.7, timeout=None, **kwargs):
            seen_timeouts.append(timeout)
            return _FakeChatModel()

        state = {
            "request": _sample_request(),
            "city_research": {
                "北京": {
                    "city": "北京",
                    "attractions": "故宫博物院",
                    "attraction_source": "amap",
                    "weather": "晴 24°C",
                    "hotels": "前门酒店",
                }
            },
            "memory_snippet": "",
            "skills_prompt": "",
        }

        with mock.patch.dict(os.environ, {"TRIP_PLANNER_TIMEOUT": "240"}), mock.patch.object(
            graph_nodes, "get_chat_model", side_effect=_fake_get_chat_model
        ):
            result = asyncio.run(graph_nodes.plan_trip_node(state))

        self.assertEqual(seen_timeouts, [240])
        self.assertIsInstance(result["trip_plan"], TripPlan)


if __name__ == "__main__":
    unittest.main()
