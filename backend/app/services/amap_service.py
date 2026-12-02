"""高德地图服务封装（零 hello-agents 依赖，基于高德 REST + MCP 协同）"""

from __future__ import annotations

import threading
import types
from typing import Any, Dict, List, Optional

from ..config import get_settings
from ..models.schemas import Location, POIInfo, WeatherInfo
from ..tools.amap_mcp import (
    amap_rest_geocode,
    amap_rest_plan_route,
    amap_rest_poi_detail,
    amap_rest_search_poi,
    amap_rest_weather,
    reset_amap_mcp_tools,
)

# 已知的高德能力集合（供 /api/map/health 兼容返回）
_DEFAULT_AMAP_CAPABILITIES = [
    {"name": "maps_text_search"},
    {"name": "maps_weather"},
    {"name": "maps_geo"},
    {"name": "maps_search_detail"},
    {"name": "maps_direction_walking"},
    {"name": "maps_direction_driving"},
    {"name": "maps_direction_transit_integrated"},
]


class AmapService:
    """高德地图同步服务封装（供 /api/map/* 与 /api/poi/* 路由经 asyncio.to_thread 调用）。"""

    def __init__(self) -> None:
        settings = get_settings()
        if not (settings.vite_amap_web_key or "").strip():
            raise ValueError("高德地图 API Key 未配置，请先在前端设置页或 .env 完成配置")
        # 保留 mcp_tool._available_tools 兼容属性，确保 /api/map/health 与旧测试无感知切换
        self.mcp_tool = types.SimpleNamespace(_available_tools=list(_DEFAULT_AMAP_CAPABILITIES))

    def search_poi(
        self, keywords: str, city: str, citylimit: bool = True
    ) -> List[POIInfo]:
        """搜索 POI，返回真实解析的 POIInfo 列表。"""
        try:
            return amap_rest_search_poi(keywords, city, citylimit=citylimit)
        except Exception as e:
            print(f"❌ POI搜索失败: {e}")
            return []

    def get_weather(self, city: str) -> List[WeatherInfo]:
        """查询未来天气，返回真实解析的 WeatherInfo 列表。"""
        try:
            return amap_rest_weather(city)
        except Exception as e:
            print(f"❌ 天气查询失败: {e}")
            return []

    def plan_route(
        self,
        origin_address: str,
        destination_address: str,
        origin_city: Optional[str] = None,
        destination_city: Optional[str] = None,
        route_type: str = "walking",
    ) -> Dict[str, Any]:
        """规划两点路线（步行 / 驾车 / 公交）。"""
        try:
            return amap_rest_plan_route(
                origin_address=origin_address,
                destination_address=destination_address,
                origin_city=origin_city,
                destination_city=destination_city,
                route_type=route_type,
            )
        except Exception as e:
            print(f"❌ 路线规划失败: {e}")
            return {}

    def geocode(self, address: str, city: Optional[str] = None) -> Optional[Location]:
        """地理编码（地址转坐标）。"""
        try:
            return amap_rest_geocode(address, city)
        except Exception as e:
            print(f"❌ 地理编码失败: {e}")
            return None

    def get_poi_detail(self, poi_id: str) -> Dict[str, Any]:
        """获取 POI 详情（含评分、票价、官方实景图片等）。"""
        try:
            return amap_rest_poi_detail(poi_id)
        except Exception as e:
            print(f"❌ 获取POI详情失败: {e}")
            return {}


# 全局线程安全单例
_amap_service: Optional[AmapService] = None
_amap_service_lock = threading.Lock()


def get_amap_service() -> AmapService:
    """获取高德地图服务实例（线程安全单例）。"""
    global _amap_service
    if _amap_service is None:
        with _amap_service_lock:
            if _amap_service is None:
                _amap_service = AmapService()
    return _amap_service


def reset_amap_service() -> None:
    """重置高德服务单例及 MCP 客户端缓存（用于运行时配置热生效）。"""
    global _amap_service
    with _amap_service_lock:
        _amap_service = None
    reset_amap_mcp_tools()
