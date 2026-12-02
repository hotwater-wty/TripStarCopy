"""高德地图工具层：langchain-mcp-adapters 异步 MCP 客户端 + 高德 REST 直连降级

设计思路：
1. 主路径通过 langchain-mcp-adapters (MultiServerMCPClient) 接入官方 `uvx amap-mcp-server`，
   直接产出标准 LangChain BaseTool，供 LangGraph 节点或 Agent 原生 Tool Calling 使用。
2. 同时封装高德 Web 服务 REST API（trust_env=False 隔离代理），在 MCP 子进程异常或同步路由
   场景下无缝降级，并补充高德 POI 官方实景图拉取能力（解决无小红书 Cookie 时前端无图问题）。
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient

from ..config import get_settings
from ..models.schemas import Location, POIInfo, WeatherInfo

AMAP_REST_BASE = "https://restapi.amap.com/v3"
_AMAP_PHOTO_CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "photo_cache"
_AMAP_PHOTO_TTL_SECONDS = 24 * 3600

# MCP 工具缓存（按 API Key 绑定，支持设置页热重置）
_mcp_tools_cache: Optional[List[BaseTool]] = None
_mcp_tools_key: str = ""
_mcp_lock: Optional[asyncio.Lock] = None


def _get_mcp_lock() -> asyncio.Lock:
    global _mcp_lock
    if _mcp_lock is None:
        _mcp_lock = asyncio.Lock()
    return _mcp_lock


def _clean_city_name(city: str) -> str:
    """高德接口要求纯城市名（如 '中国-西安' -> '西安'）。"""
    return city.split("-")[-1].strip() if city else ""


def _build_mcp_env(amap_key: str) -> Dict[str, str]:
    """为 amap-mcp-server 子进程构建干净环境变量（保留 PATH，移除代理变量）。"""
    env = dict(os.environ)
    for proxy_key in (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
    ):
        env.pop(proxy_key, None)
    env["AMAP_MAPS_API_KEY"] = amap_key
    return env


def create_amap_mcp_client(amap_key: Optional[str] = None) -> MultiServerMCPClient:
    """创建指向 `uvx amap-mcp-server` 的 MultiServerMCPClient。"""
    key = (amap_key or get_settings().vite_amap_web_key or "").strip()
    if not key:
        raise ValueError("高德地图 Web 服务 Key (VITE_AMAP_WEB_KEY) 未配置")

    return MultiServerMCPClient(
        connections={
            "amap": {
                "transport": "stdio",
                "command": "uvx",
                # 显式锁定 Python 3.12 与兼容的 pydantic 版本，避免系统默认 Python 3.14 / 新版 pydantic
                # 导致老版 amap-mcp-server 内嵌 fastmcp 报 eval_type_backport ImportError
                "args": ["--python", "3.12", "--with", "pydantic<2.11", "amap-mcp-server"],
                "env": _build_mcp_env(key),
            }
        },
        tool_name_prefix=False,
    )


async def get_amap_mcp_tools(*, force_refresh: bool = False) -> List[BaseTool]:
    """异步发现并缓存高德 MCP 工具列表（返回标准 LangChain BaseTool）。"""
    global _mcp_tools_cache, _mcp_tools_key

    key = (get_settings().vite_amap_web_key or "").strip()
    if not key:
        raise ValueError("高德地图 Web 服务 Key (VITE_AMAP_WEB_KEY) 未配置")

    if not force_refresh and _mcp_tools_cache is not None and _mcp_tools_key == key:
        return _mcp_tools_cache

    async with _get_mcp_lock():
        if not force_refresh and _mcp_tools_cache is not None and _mcp_tools_key == key:
            return _mcp_tools_cache

        client = create_amap_mcp_client(key)
        tools = await client.get_tools(server_name="amap")
        _mcp_tools_cache = tools
        _mcp_tools_key = key
        print(f"✅ [AmapMCP] 已通过 langchain-mcp-adapters 加载 {len(tools)} 个高德 MCP 工具")
        return tools


def reset_amap_mcp_tools() -> None:
    """重置 MCP 工具缓存（供设置页保存新 Key 后热生效）。"""
    global _mcp_tools_cache, _mcp_tools_key, _mcp_lock
    _mcp_tools_cache = None
    _mcp_tools_key = ""
    _mcp_lock = None


def _stringify_tool_output(raw: Any) -> str:
    """将 MCP Tool 返回值（str / list[dict] / dict）规整为字符串。"""
    if raw is None:
        return ""
    if isinstance(raw, str):
        return raw
    if isinstance(raw, list):
        text_parts: List[str] = []
        for item in raw:
            if isinstance(item, dict) and item.get("type") == "text":
                text_parts.append(str(item.get("text", "")))
            else:
                text_parts.append(json.dumps(item, ensure_ascii=False))
        return "\n".join(text_parts)
    if isinstance(raw, dict):
        return json.dumps(raw, ensure_ascii=False)
    return str(raw)


async def call_amap_mcp_tool(
    tool_name: str,
    arguments: Dict[str, Any],
    *,
    timeout: float = 20.0,
) -> str:
    """按工具名调用高德 MCP 工具，返回规范化文本结果。"""
    tools = await get_amap_mcp_tools()
    tool_map = {t.name: t for t in tools}
    tool = tool_map.get(tool_name)
    if tool is None:
        # 兼容带前缀或不带前缀的工具命名
        for name, candidate in tool_map.items():
            if name.endswith(tool_name):
                tool = candidate
                break
    if tool is None:
        raise KeyError(f"未在高德 MCP 服务中找到工具: {tool_name}（可用: {list(tool_map.keys())}）")

    raw = await asyncio.wait_for(tool.ainvoke(arguments), timeout=timeout)
    return _stringify_tool_output(raw)


# ==================== 高德 Web 服务 REST 直连（降级 + 同步服务复用） ====================


def _parse_location(location_str: str) -> Optional[Location]:
    if not location_str or "," not in location_str:
        return None
    try:
        lon, lat = location_str.split(",", 1)
        return Location(longitude=float(lon), latitude=float(lat))
    except (ValueError, TypeError):
        return None


def _get_amap_key_or_raise() -> str:
    key = (get_settings().vite_amap_web_key or "").strip()
    if not key:
        raise ValueError("高德地图 API Key 未配置，请先在前端设置页或 backend/.env 中配置 VITE_AMAP_WEB_KEY")
    return key


def amap_rest_search_poi_raw(
    keywords: str,
    city: str = "",
    *,
    citylimit: bool = True,
    types: str = "",
    offset: int = 10,
    extensions: str = "all",
    timeout: float = 10.0,
) -> List[Dict[str, Any]]:
    """调用高德 REST /v3/place/text 返回原始 POI 字典列表（含 biz_ext / photos）。"""
    key = _get_amap_key_or_raise()
    params: Dict[str, Any] = {
        "key": key,
        "keywords": keywords,
        "city": _clean_city_name(city),
        "citylimit": "true" if citylimit else "false",
        "offset": offset,
        "page": 1,
        "extensions": extensions,
        "output": "JSON",
    }
    if types:
        params["types"] = types

    with httpx.Client(timeout=timeout, trust_env=False) as client:
        resp = client.get(f"{AMAP_REST_BASE}/place/text", params=params)
        resp.raise_for_status()
        data = resp.json()

    if data.get("status") != "1":
        info = data.get("info", "")
        infocode = data.get("infocode", "")
        if info == "USERKEY_PLAT_NOMATCH":
            print(
                "⚠️  [AmapREST] 高德 Key 平台类型不匹配 (USERKEY_PLAT_NOMATCH / 10009)："
                "backend/.env 中的 VITE_AMAP_WEB_KEY 必须是「Web服务」类型，而非「Web端(JS API)」类型。"
            )
        elif info:
            print(f"⚠️  [AmapREST] /place/text 返回失败: info={info} infocode={infocode}")
        return []
    pois = data.get("pois") or []
    return pois if isinstance(pois, list) else []


def amap_rest_search_poi(
    keywords: str,
    city: str,
    *,
    citylimit: bool = True,
    offset: int = 10,
) -> List[POIInfo]:
    """同步搜索高德 POI 并转为强类型 POIInfo 列表。"""
    raw_pois = amap_rest_search_poi_raw(
        keywords, city, citylimit=citylimit, offset=offset, extensions="base"
    )
    results: List[POIInfo] = []
    for item in raw_pois:
        loc = _parse_location(str(item.get("location") or ""))
        if loc is None:
            continue
        addr = item.get("address")
        if isinstance(addr, list):
            addr = ", ".join(str(x) for x in addr if x)
        tel = item.get("tel")
        if isinstance(tel, list):
            tel = tel[0] if tel else None
        results.append(
            POIInfo(
                id=str(item.get("id") or ""),
                name=str(item.get("name") or ""),
                type=str(item.get("type") or ""),
                address=str(addr or ""),
                location=loc,
                tel=str(tel) if tel else None,
            )
        )
    return results


def amap_rest_weather(city: str, *, timeout: float = 10.0) -> List[WeatherInfo]:
    """同步查询高德未来天气预报，返回强类型 WeatherInfo 列表。"""
    key = _get_amap_key_or_raise()
    clean_city = _clean_city_name(city)
    params = {
        "key": key,
        "city": clean_city,
        "extensions": "all",
        "output": "JSON",
    }
    with httpx.Client(timeout=timeout, trust_env=False) as client:
        resp = client.get(f"{AMAP_REST_BASE}/weather/weatherInfo", params=params)
        resp.raise_for_status()
        data = resp.json()

    forecasts = data.get("forecasts") or []
    if not forecasts:
        return []
    casts = forecasts[0].get("casts") or []
    city_label = forecasts[0].get("city") or clean_city
    return [
        WeatherInfo(
            date=str(c.get("date") or ""),
            city=str(city_label),
            day_weather=str(c.get("dayweather") or ""),
            night_weather=str(c.get("nightweather") or ""),
            day_temp=c.get("daytemp", 0),
            night_temp=c.get("nighttemp", 0),
            wind_direction=str(c.get("daywind") or ""),
            wind_power=str(c.get("daypower") or ""),
        )
        for c in casts
    ]


def amap_rest_geocode(address: str, city: Optional[str] = None, *, timeout: float = 8.0) -> Optional[Location]:
    """同步高德地理编码（地址 -> 经纬度）。"""
    key = _get_amap_key_or_raise()
    params: Dict[str, Any] = {
        "key": key,
        "address": address,
        "output": "JSON",
    }
    if city:
        params["city"] = _clean_city_name(city)

    with httpx.Client(timeout=timeout, trust_env=False) as client:
        resp = client.get(f"{AMAP_REST_BASE}/geocode/geo", params=params)
        resp.raise_for_status()
        data = resp.json()

    if data.get("status") != "1":
        return None
    geocodes = data.get("geocodes") or []
    if not geocodes:
        return None
    return _parse_location(str(geocodes[0].get("location") or ""))


def amap_rest_poi_detail(poi_id: str, *, timeout: float = 10.0) -> Dict[str, Any]:
    """同步查询高德 POI 详情（含评分、票价、官方图片等）。"""
    key = _get_amap_key_or_raise()
    params = {"key": key, "id": poi_id, "output": "JSON"}
    with httpx.Client(timeout=timeout, trust_env=False) as client:
        resp = client.get(f"{AMAP_REST_BASE}/place/detail", params=params)
        resp.raise_for_status()
        data = resp.json()
    pois = data.get("pois") or []
    return pois[0] if pois else {}


def amap_rest_plan_route(
    origin_address: str,
    destination_address: str,
    origin_city: Optional[str] = None,
    destination_city: Optional[str] = None,
    route_type: str = "walking",
    *,
    timeout: float = 10.0,
) -> Dict[str, Any]:
    """同步规划两点路线（先地理编码，再请求高德路线规划接口）。"""
    origin_loc = amap_rest_geocode(origin_address, origin_city)
    dest_loc = amap_rest_geocode(destination_address, destination_city or origin_city)
    if not origin_loc or not dest_loc:
        return {}

    key = _get_amap_key_or_raise()
    origin_str = f"{origin_loc.longitude},{origin_loc.latitude}"
    dest_str = f"{dest_loc.longitude},{dest_loc.latitude}"

    endpoint_map = {
        "walking": f"{AMAP_REST_BASE}/direction/walking",
        "driving": f"{AMAP_REST_BASE}/direction/driving",
        "transit": f"{AMAP_REST_BASE}/direction/transit/integrated",
    }
    endpoint = endpoint_map.get(route_type, endpoint_map["walking"])
    params: Dict[str, Any] = {
        "key": key,
        "origin": origin_str,
        "destination": dest_str,
        "output": "JSON",
    }
    if route_type == "transit" and origin_city:
        params["city"] = _clean_city_name(origin_city)

    with httpx.Client(timeout=timeout, trust_env=False) as client:
        resp = client.get(endpoint, params=params)
        resp.raise_for_status()
        data = resp.json()

    if data.get("status") != "1":
        return {}
    route = data.get("route") or {}
    paths = route.get("paths") or route.get("transits") or []
    if not paths:
        return {}
    first = paths[0]
    distance = float(first.get("distance", 0) or 0)
    duration = int(float(first.get("duration", 0) or 0))
    return {
        "distance": distance,
        "duration": duration,
        "route_type": route_type,
        "description": f"全程约 {distance / 1000:.1f} 公里，预计 {max(1, duration // 60)} 分钟",
    }


# ==================== 高德 POI 官方实景图兜底（无小红书 Cookie 也能出图） ====================


def _photo_cache_paths(cache_key: str) -> Tuple[Path, Path]:
    digest = hashlib.sha256(cache_key.encode("utf-8")).hexdigest()
    return (
        _AMAP_PHOTO_CACHE_DIR / f"{digest}.img",
        _AMAP_PHOTO_CACHE_DIR / f"{digest}.meta",
    )


def get_amap_photo_url_sync(keyword: str, city: str = "") -> str:
    """根据景点名称从高德 POI 获取首张官方图片 URL（失败返回空串）。"""
    if not (get_settings().vite_amap_web_key or "").strip():
        return ""
    try:
        pois = amap_rest_search_poi_raw(
            keyword, city=city, citylimit=bool(city), offset=5, extensions="all"
        )
        for poi in pois:
            photos = poi.get("photos") or []
            if isinstance(photos, list):
                for photo in photos:
                    url = str(photo.get("url") or "").strip() if isinstance(photo, dict) else ""
                    if url.startswith(("http://", "https://")):
                        return url
    except Exception as e:
        print(f"⚠️  [AmapPhoto] 获取高德 POI 图片失败 ({keyword}): {e}")
    return ""


def fetch_amap_photo_bytes_sync(keyword: str, city: str = "") -> Optional[Tuple[bytes, str]]:
    """按景点名从高德 POI 下载官方图片字节并写入磁盘缓存。"""
    cache_key = f"amap_kw:{city}:{keyword}"
    img_path, meta_path = _photo_cache_paths(cache_key)
    if img_path.exists() and meta_path.exists():
        if time.time() - img_path.stat().st_mtime < _AMAP_PHOTO_TTL_SECONDS:
            try:
                ctype = meta_path.read_text(encoding="utf-8").strip() or "image/jpeg"
                return img_path.read_bytes(), ctype
            except OSError:
                pass

    url = get_amap_photo_url_sync(keyword, city=city)
    if not url:
        return None

    try:
        with httpx.Client(timeout=12.0, follow_redirects=True, trust_env=False) as client:
            resp = client.get(url)
            if resp.status_code != 200 or not resp.content:
                return None
            ctype = resp.headers.get("content-type", "image/jpeg").split(";")[0].strip()
            if not ctype.startswith("image/"):
                return None
            _AMAP_PHOTO_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            img_path.write_bytes(resp.content)
            meta_path.write_text(ctype, encoding="utf-8")
            return resp.content, ctype
    except Exception as e:
        print(f"⚠️  [AmapPhoto] 下载高德 POI 图片失败 ({keyword}): {e}")
        return None
