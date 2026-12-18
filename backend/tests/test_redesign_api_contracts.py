"""重构期新增接口契约测试：行程保存、设置脱敏、图片接口带城市。"""

import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi import HTTPException

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import config
from app.api.routes import poi as poi_routes
from app.api.routes import trip as trip_routes
from app.models.schemas import (
    Attraction,
    Budget,
    DayPlan,
    Location,
    TripPlan,
    TripPlanUpdateRequest,
)


def _make_plan(ticket_price: int = 40) -> TripPlan:
    return TripPlan(
        city="北京",
        cities=["北京"],
        start_date="2026-12-22",
        end_date="2026-12-22",
        days=[
            DayPlan(
                date="2026-12-22",
                day_index=0,
                city="北京",
                description="故宫一日游",
                transportation="公共交通",
                accommodation="经济型酒店",
                attractions=[
                    Attraction(
                        name="故宫博物院",
                        address="北京市东城区景山前街4号",
                        location=Location(longitude=116.397, latitude=39.918),
                        visit_duration=240,
                        description="世界最大规模木结构宫殿建筑群",
                        ticket_price=ticket_price,
                    )
                ],
                meals=[],
            )
        ],
        weather_info=[],
        overall_suggestions="1. 提前预约。",
        budget=Budget(total_attractions=ticket_price, total=ticket_price),
    )


class TripPlanUpdateTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._orig_tasks = trip_routes._tasks
        self._orig_dir = trip_routes._TASKS_DATA_DIR
        trip_routes._tasks = {}
        trip_routes._TASKS_DATA_DIR = Path(self._tmp.name)

    def tearDown(self):
        trip_routes._tasks = self._orig_tasks
        trip_routes._TASKS_DATA_DIR = self._orig_dir
        self._tmp.cleanup()

    def _write_task(self, plan_id: str, status: str, plan: TripPlan | None = None) -> None:
        payload = {
            "task_id": plan_id,
            "plan_id": plan_id,
            "status": status,
            "stage": status,
            "progress": 100,
            "message": "",
            "result": {
                "success": True,
                "message": "旅行计划生成成功",
                "plan_id": plan_id,
                "data": plan.model_dump(mode="json") if plan else None,
            },
            "request_payload": {"language": "zh-CN"},
        }
        (Path(self._tmp.name) / f"{plan_id}.json").write_text(
            json.dumps(payload, ensure_ascii=False), encoding="utf-8"
        )

    def test_update_persists_plan_and_rebuilds_graph(self):
        plan_id = "upd00001"
        self._write_task(plan_id, "completed", _make_plan(40))

        edited = _make_plan(ticket_price=20)
        edited.days[0].description = "故宫半日游"
        resp = asyncio.run(
            trip_routes.update_trip_plan(plan_id, TripPlanUpdateRequest(plan=edited))
        )

        self.assertTrue(resp.success)
        self.assertEqual(resp.plan_id, plan_id)
        self.assertIsNotNone(resp.result)
        self.assertEqual(resp.result.data.days[0].description, "故宫半日游")
        self.assertEqual(resp.result.data.days[0].attractions[0].ticket_price, 20)
        self.assertTrue(resp.result.graph_data and resp.result.graph_data.nodes)

        saved = json.loads(
            (Path(self._tmp.name) / f"{plan_id}.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            saved["result"]["data"]["days"][0]["attractions"][0]["ticket_price"], 20
        )
        self.assertIn("graph_data", saved["result"])

    def test_update_missing_task_returns_404(self):
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(
                trip_routes.update_trip_plan("nope0000", TripPlanUpdateRequest(plan=_make_plan()))
            )
        self.assertEqual(ctx.exception.status_code, 404)

    def test_update_unfinished_task_returns_409(self):
        plan_id = "proc0001"
        self._write_task(plan_id, "processing")
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(
                trip_routes.update_trip_plan(plan_id, TripPlanUpdateRequest(plan=_make_plan()))
            )
        self.assertEqual(ctx.exception.status_code, 409)


class RuntimeSettingsViewTests(unittest.TestCase):
    def setUp(self):
        self._saved = {
            key: getattr(config.settings, key) for key in config._RUNTIME_SETTING_KEYS
        }
        self._orig_overrides = dict(config._runtime_overrides)
        self._orig_file = config._RUNTIME_SETTINGS_FILE
        self._tmp = tempfile.TemporaryDirectory()
        config._RUNTIME_SETTINGS_FILE = Path(self._tmp.name) / "runtime_settings.json"
        config._runtime_overrides = {}

    def tearDown(self):
        for key, value in self._saved.items():
            setattr(config.settings, key, value)
        config._runtime_overrides = self._orig_overrides
        config._RUNTIME_SETTINGS_FILE = self._orig_file
        self._tmp.cleanup()

    def test_view_hides_secret_values(self):
        config.settings.openai_api_key = "sk-secret-value-1234567890"
        config.settings.xhs_cookie = "a1=super-secret-cookie-value"
        config.settings.openai_base_url = "https://example.test/v1"

        view = config.get_runtime_settings()
        dumped = json.dumps(view, ensure_ascii=False)

        self.assertNotIn("sk-secret-value", dumped)
        self.assertNotIn("super-secret-cookie", dumped)
        self.assertTrue(view["has_openai_api_key"])
        self.assertEqual(view["openai_api_key_hint"], "7890")
        self.assertTrue(view["has_xhs_cookie"])
        self.assertEqual(view["openai_base_url"], "https://example.test/v1")
        self.assertFalse(view["has_google_maps_api_key"])

    def test_update_only_touches_submitted_fields_and_clears_on_empty(self):
        config.settings.openai_api_key = "sk-original-key-0000"
        config.settings.openai_model = "base-model"

        config.update_runtime_settings({"openai_model": "new-model"})
        self.assertEqual(config.settings.openai_api_key, "sk-original-key-0000")
        self.assertEqual(config.settings.openai_model, "new-model")

        config.update_runtime_settings({"openai_api_key": ""})
        self.assertEqual(config.settings.openai_api_key, "")

        config.update_runtime_settings({"openai_api_key": "sk-xxxx••••yyyy"})
        self.assertEqual(config.settings.openai_api_key, "")
        overrides = json.loads(config._RUNTIME_SETTINGS_FILE.read_text(encoding="utf-8"))
        self.assertEqual(overrides["openai_model"], "new-model")


class PoiImageCityTests(unittest.TestCase):
    def test_image_name_branch_forwards_city_to_amap_fallback(self):
        fake_settings = mock.Mock(xhs_cookie="")
        fallback = mock.Mock(return_value=(b"img-bytes", "image/jpeg"))

        with mock.patch.object(config, "get_settings", return_value=fake_settings), \
                mock.patch("app.tools.amap_mcp.fetch_amap_photo_bytes_sync", fallback):
            resp = asyncio.run(
                poi_routes.proxy_attraction_image(name="天安门广场", city="北京", url=None)
            )

        fallback.assert_called_once_with("天安门广场", "北京")
        self.assertEqual(resp.body, b"img-bytes")
        self.assertEqual(resp.media_type, "image/jpeg")

    def test_image_name_branch_returns_404_when_no_source(self):
        fake_settings = mock.Mock(xhs_cookie="")
        with mock.patch.object(config, "get_settings", return_value=fake_settings), \
                mock.patch("app.tools.amap_mcp.fetch_amap_photo_bytes_sync", mock.Mock(return_value=None)):
            with self.assertRaises(HTTPException) as ctx:
                asyncio.run(poi_routes.proxy_attraction_image(name="不存在的地方", city="北京"))
        self.assertEqual(ctx.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
