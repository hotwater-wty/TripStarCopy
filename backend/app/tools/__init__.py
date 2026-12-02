"""外部工具与多源数据层（高德 MCP + REST 降级 + 多源景点策略）"""

from .amap_mcp import (
    amap_rest_geocode,
    amap_rest_plan_route,
    amap_rest_poi_detail,
    amap_rest_search_poi,
    amap_rest_search_poi_raw,
    amap_rest_weather,
    call_amap_mcp_tool,
    fetch_amap_photo_bytes_sync,
    get_amap_mcp_tools,
    get_amap_photo_url_sync,
    reset_amap_mcp_tools,
)
from .attraction_sources import AttractionResearchResult, fetch_city_attractions

__all__ = [
    "AttractionResearchResult",
    "amap_rest_geocode",
    "amap_rest_plan_route",
    "amap_rest_poi_detail",
    "amap_rest_search_poi",
    "amap_rest_search_poi_raw",
    "amap_rest_weather",
    "call_amap_mcp_tool",
    "fetch_amap_photo_bytes_sync",
    "fetch_city_attractions",
    "get_amap_mcp_tools",
    "get_amap_photo_url_sync",
    "reset_amap_mcp_tools",
]
