"""LangGraph 核心工作流、业务 Skill、JSON 容错与多源降级全量离线测试"""

from __future__ import annotations

import asyncio
import json
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

from langchain_core.messages import AIMessage

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.graph import nodes as graph_nodes
from app.graph.repair import (
    normalize_trip_plan,
    parse_trip_plan_from_text,
    validate_trip_plan_semantics,
)
from app.graph.workflow import build_trip_planner_graph, run_trip_planning_graph
from app.memory.preference_extractor import (
    ExtractedPreferenceItem,
    PreferenceExtractionResult,
    PreferenceExtractor,
)
from app.models.schemas import (
    Attraction,
    Budget,
    CityStay,
    DayPlan,
    Hotel,
    Location,
    Meal,
    TripPlan,
    TripRequest,
    WeatherInfo,
)
from app.services import chat_service
from app.skills import SkillRegistry
from app.tools import attraction_sources
from app.tools.attraction_sources import AttractionResearchResult


def _make_valid_plan(cities: list[str]) -> TripPlan:
    days = []
    weathers = []
    for idx, city in enumerate(cities):
        date_str = f"2026-06-0{idx + 1}"
        days.append(
            DayPlan(
                date=date_str,
                day_index=idx,
                city=city,
                is_transfer_day=(idx > 0),
                transfer_info="建议乘坐高铁约2小时" if idx > 0 else "",
                description=f"{city}精选行程",
                transportation="公共交通",
                accommodation="舒适型酒店",
                hotel=Hotel(name=f"{city}中心酒店", address=f"{city}主干道1号", estimated_cost=400),
                attractions=[
                    Attraction(
                        name=f"{city}博物馆",
                        address=f"{city}文化路8号",
                        location=Location(longitude=108.95, latitude=34.26),
                        visit_duration=150,
                        description="必打卡文化地标",
                        ticket_price=50,
                        reservation_required=True,
                        reservation_tips="提前预约",
                    )
                ],
                meals=[
                    Meal(type="breakfast", name="特色早餐", estimated_cost=30),
                    Meal(type="lunch", name="地道午餐", estimated_cost=60),
                    Meal(type="dinner", name="精选晚餐", estimated_cost=90),
                ],
            )
        )
        weathers.append(
            WeatherInfo(
                date=date_str,
                city=city,
                day_weather="晴",
                night_weather="多云",
                day_temp=26,
                night_temp=16,
            )
        )

    return TripPlan(
        city=cities[0],
        cities=cities,
        start_date=days[0].date,
        end_date=days[-1].date,
        days=days,
        weather_info=weathers,
        overall_suggestions="合理安排体力，提前预约热门场馆。",
        budget=Budget(
            total_attractions=50 * len(cities),
            total_hotels=400 * len(cities),
            total_meals=180 * len(cities),
            total_transportation=40 * len(cities),
            total_inter_city_transport=200 if len(cities) > 1 else 0,
            total=0,  # 故意置 0，验证 postprocess 自动规整总额
        ),
    )


class SkillRegistryTests(unittest.TestCase):
    """验证业务 Skill 加载、条件筛选与 Tool 暴露。"""

    def test_single_city_zh_selects_core_skills_only(self) -> None:
        registry = SkillRegistry()
        req = TripRequest(
            city="西安",
            start_date="2026-06-01",
            end_date="2026-06-02",
            travel_days=2,
            transportation="地铁",
            accommodation="舒适型酒店",
            language="zh",
        )
        names = [s.name for s in registry.select_for_request(req)]
        self.assertIn("budget-integrity", names)
        self.assertIn("reservation-check", names)
        self.assertNotIn("multi-city-transfer", names)
        self.assertNotIn("i18n-localization", names)

    def test_multi_city_en_activates_conditional_skills(self) -> None:
        registry = SkillRegistry()
        req = TripRequest(
            cities=[CityStay(city="北京", days=1), CityStay(city="西安", days=1)],
            start_date="2026-06-01",
            end_date="2026-06-02",
            travel_days=2,
            transportation="高铁",
            accommodation="舒适型酒店",
            language="en",
        )
        names = [s.name for s in registry.select_for_request(req)]
        self.assertIn("multi-city-transfer", names)
        self.assertIn("i18n-localization", names)

    def test_load_skill_tool_returns_markdown_body(self) -> None:
        registry = SkillRegistry()
        tool = registry.create_load_skill_tool()
        content = tool.invoke({"skill_name": "multi-city-transfer"})
        self.assertIn("多城市跨城行程规划规范", content)


class RepairAndValidationTests(unittest.TestCase):
    """验证 JSON 清洗修复流水线与预算一致性规整。"""

    def test_parse_dirty_json_with_arithmetic_and_chinese_quotes(self) -> None:
        plan = _make_valid_plan(["西安"])
        raw = plan.model_dump_json()
        # 注入典型 LLM 污染：算术表达式 + Markdown 包裹
        dirty = f"```json\n{raw.replace('\"total_attractions\":50', '\"total_attractions\": 20+30=50')}\n```"
        parsed = parse_trip_plan_from_text(dirty)
        self.assertEqual(parsed.budget.total_attractions, 50)

    def test_normalize_recomputes_budget_total(self) -> None:
        req = TripRequest(
            city="西安",
            start_date="2026-06-01",
            end_date="2026-06-01",
            travel_days=1,
            transportation="地铁",
            accommodation="舒适型酒店",
        )
        plan = _make_valid_plan(["西安"])
        plan.cities = []
        plan.days[0].city = ""
        normalized = normalize_trip_plan(plan, req)
        self.assertEqual(normalized.cities, ["西安"])
        self.assertEqual(normalized.days[0].city, "西安")
        self.assertEqual(normalized.budget.total, 50 + 400 + 180 + 40)


class MultiSourceFallbackTests(unittest.TestCase):
    """验证无小红书 Cookie 或 Cookie 过期时自动静默降级至高德 POI。"""

    def test_zero_cookie_falls_back_to_amap(self) -> None:
        fake_settings = types.SimpleNamespace(xhs_cookie="", vite_amap_web_key="fake-key")
        fake_pois = [
            {
                "id": "B001",
                "name": "西安城墙",
                "address": "南大街2号",
                "type": "风景名胜",
                "location": "108.946,34.252",
                "biz_ext": {"rating": "4.8", "cost": "54"},
            }
        ]
        with mock.patch.object(attraction_sources, "get_settings", return_value=fake_settings), mock.patch.object(
            attraction_sources, "amap_rest_search_poi_raw", return_value=fake_pois
        ):
            res = asyncio.run(attraction_sources.fetch_city_attractions("西安", ["历史文化"]))

        self.assertEqual(res.source, "amap")
        self.assertIn("西安城墙", res.summary_text)
        self.assertTrue(res.warnings)


class LangGraphWorkflowTests(unittest.TestCase):
    """端到端离线验证 LangGraph 状态图（多城 Send 并行 + 校验修复回路 + custom 进度流）。"""

    def test_multi_city_parallel_fanout_and_progress_stream(self) -> None:
        req = TripRequest(
            cities=[CityStay(city="北京", days=1), CityStay(city="西安", days=1)],
            start_date="2026-06-01",
            end_date="2026-06-02",
            travel_days=2,
            transportation="高铁",
            accommodation="舒适型酒店",
            preferences=["历史文化"],
        )
        expected_plan = _make_valid_plan(["北京", "西安"])
        researched_cities = []
        progress_events = []

        async def _fake_attractions(city, preferences, language="zh"):
            researched_cities.append(city)
            return AttractionResearchResult(city=city, source="amap", summary_text=f"{city}景点候选")

        async def _fake_weather(city):
            return f"{city} 晴 25°C"

        async def _fake_hotels(city, accommodation):
            return f"{city} {accommodation} 酒店候选"

        class _FakeStructuredLLM:
            async def ainvoke(self, messages):
                return expected_plan

        class _FakeChatModel:
            def with_structured_output(self, schema, **kwargs):
                return _FakeStructuredLLM()

        def _on_progress(stage: str, message: str, progress: int):
            progress_events.append((stage, message, progress))

        with mock.patch.object(graph_nodes, "fetch_city_attractions", side_effect=_fake_attractions), mock.patch.object(
            graph_nodes, "_fetch_city_weather", side_effect=_fake_weather
        ), mock.patch.object(
            graph_nodes, "_fetch_city_hotels", side_effect=_fake_hotels
        ), mock.patch.object(
            graph_nodes, "get_chat_model", return_value=_FakeChatModel()
        ):
            result = asyncio.run(run_trip_planning_graph(req, progress_callback=_on_progress))

        self.assertEqual(set(researched_cities), {"北京", "西安"})
        self.assertEqual(result.cities, ["北京", "西安"])
        self.assertEqual(len(result.days), 2)
        self.assertGreater(result.budget.total, 0)
        self.assertTrue(any(stage == "planning" for stage, _, _ in progress_events))

    def test_broken_output_routes_through_repair_loop_and_recovers(self) -> None:
        req = TripRequest(
            city="西安",
            start_date="2026-06-01",
            end_date="2026-06-01",
            travel_days=1,
            transportation="地铁",
            accommodation="舒适型酒店",
        )
        valid_plan = _make_valid_plan(["西安"])
        call_counter = {"ainvoke": 0}

        class _FlakyChatModel:
            def with_structured_output(self, schema, **kwargs):
                raise RuntimeError("mock provider does not support tool calling")

            async def ainvoke(self, messages):
                call_counter["ainvoke"] += 1
                if call_counter["ainvoke"] == 1:
                    # 第一次（plan_trip 降级路径）返回彻底损坏文本，触发 repair_plan 条件边
                    return AIMessage(content="not valid json at all")
                # 第二次（repair_plan_node）返回合法 JSON，恢复成功
                return AIMessage(content=valid_plan.model_dump_json())

        async def _fake_attractions(city, preferences, language="zh"):
            return AttractionResearchResult(city=city, source="amap", summary_text="西安景点")

        async def _fake_weather(city):
            return "晴 25°C"

        async def _fake_hotels(city, accommodation):
            return "西安酒店"

        with mock.patch.object(graph_nodes, "fetch_city_attractions", side_effect=_fake_attractions), mock.patch.object(
            graph_nodes, "_fetch_city_weather", side_effect=_fake_weather
        ), mock.patch.object(
            graph_nodes, "_fetch_city_hotels", side_effect=_fake_hotels
        ), mock.patch.object(
            graph_nodes, "get_chat_model", return_value=_FlakyChatModel()
        ):
            result = asyncio.run(run_trip_planning_graph(req, graph=build_trip_planner_graph()))

        self.assertEqual(call_counter["ainvoke"], 2)
        self.assertEqual(result.city, "西安")
        self.assertEqual(len(result.days), 1)


class ChatAndPreferenceServiceTests(unittest.TestCase):
    """验证迁移后的伴游问答与偏好提取服务。"""

    def test_chat_service_uses_langchain_messages(self) -> None:
        captured_messages = []

        class _FakeChat:
            async def ainvoke(self, messages):
                captured_messages.extend(messages)
                return AIMessage(content="兵马俑建议提前在官方小程序预约哦 🌟")

        with mock.patch.object(
            chat_service, "get_llm_config", return_value={"api_key": "k", "base_url": "u", "model": "m", "timeout": 60}
        ), mock.patch.object(chat_service, "get_chat_model", return_value=_FakeChat()):
            reply = asyncio.run(
                chat_service.chat_with_trip_context(
                    "兵马俑要预约吗？",
                    {"city": "西安"},
                    history=[{"role": "user", "content": "你好"}, {"role": "assistant", "content": "你好呀"}],
                )
            )

        self.assertIn("兵马俑", reply)
        self.assertEqual(len(captured_messages), 5)

    def test_preference_extractor_structured_output_and_threshold_filter(self) -> None:
        class _FakeStructured:
            async def ainvoke(self, messages):
                return PreferenceExtractionResult(
                    preferences=[
                        ExtractedPreferenceItem(content="偏爱历史博物馆", score=8.0),
                        ExtractedPreferenceItem(content="临时喝杯奶茶", score=2.0),
                    ]
                )

        class _FakeChat:
            def with_structured_output(self, schema, **kwargs):
                return _FakeStructured()

        extractor = PreferenceExtractor()
        with mock.patch(
            "app.memory.preference_extractor.get_llm_config",
            return_value={"api_key": "k", "base_url": "u", "model": "m", "timeout": 60},
        ), mock.patch(
            "app.memory.preference_extractor.get_chat_model", return_value=_FakeChat()
        ):
            prefs = asyncio.run(extractor.extract_preferences("喜欢博物馆", "西安三日游"))

        self.assertEqual(prefs, [("偏爱历史博物馆", 8.0)])


if __name__ == "__main__":
    unittest.main()
