"""多源景点取数策略（小红书可选增强 + 高德 POI 零 Cookie 保底）

设计目标：
- 彻底消除原项目「小红书 Cookie 过期/未配置 → 整个行程规划直接失败」的单点故障。
- 若配置了有效 XHS_COOKIE，优先用小红书获取真实网友评价与预约贴士；
- 若未配置或触发 300011 风控/网络异常，自动静默降级至高德官方 POI（含精准经纬度/评分/参考票价）。
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal

from ..config import get_settings
from .amap_mcp import amap_rest_search_poi_raw, call_amap_mcp_tool


@dataclass
class AttractionResearchResult:
    """单城市景点调研结果。"""

    city: str
    source: Literal["xhs", "amap"]
    summary_text: str
    warnings: List[str] = field(default_factory=list)


def _format_amap_pois_for_planner(city: str, pois: List[Dict[str, Any]]) -> str:
    """将高德原始 POI 字典整理为结构化候选文本（附精准经纬度与参考票价）。"""
    lines = [
        f"以下是来自高德地图官方 POI 库的 {city} 热门景点候选（均含真实经纬度坐标，图片由前端自动拉取）："
    ]
    seen_names: set[str] = set()
    for poi in pois:
        name = str(poi.get("name") or "").strip()
        if not name or name in seen_names:
            continue
        seen_names.add(name)

        loc_raw = str(poi.get("location") or "")
        location = None
        if "," in loc_raw:
            try:
                lon, lat = loc_raw.split(",", 1)
                location = {"longitude": float(lon), "latitude": float(lat)}
            except ValueError:
                location = None

        biz = poi.get("biz_ext") if isinstance(poi.get("biz_ext"), dict) else {}
        rating = biz.get("rating") if biz else None
        cost = biz.get("cost") if biz else None
        if isinstance(rating, list):
            rating = rating[0] if rating else ""
        if isinstance(cost, list):
            cost = cost[0] if cost else ""

        addr = poi.get("address")
        if isinstance(addr, list):
            addr = ", ".join(str(x) for x in addr if x)

        record = {
            "name": name,
            "address": str(addr or ""),
            "category": str(poi.get("type") or "景点"),
            "location": location,
            "rating": str(rating or ""),
            "reference_cost": str(cost or ""),
            "poi_id": str(poi.get("id") or ""),
        }
        lines.append(json.dumps(record, ensure_ascii=False))

    if len(lines) == 1:
        return f"未在高德 POI 库检索到 {city} 的明确景点，请结合常识规划 {city} 经典景点。"
    return "\n".join(lines)


async def _fetch_amap_attractions(city: str, keywords: str) -> str:
    """高德零 Cookie 景点取数：优先 REST 获取富字段（含坐标/评分/票价），失败时回退 MCP。"""
    search_kw = f"{keywords} 景点" if keywords and keywords != "景点" else "风景名胜 景点"
    try:
        pois = await asyncio.to_thread(
            amap_rest_search_poi_raw,
            search_kw,
            city,
            citylimit=True,
            offset=12,
            extensions="all",
        )
        if not pois and search_kw != "旅游景点":
            pois = await asyncio.to_thread(
                amap_rest_search_poi_raw,
                "旅游景点",
                city,
                citylimit=True,
                offset=12,
                extensions="all",
            )
        if pois:
            return _format_amap_pois_for_planner(city, pois)
    except Exception as rest_err:
        print(f"⚠️  [AttractionSource] 高德 REST 景点搜索异常 ({city}): {rest_err}，尝试高德 MCP...")

    # MCP 备选
    try:
        mcp_text = await call_amap_mcp_tool(
            "maps_text_search",
            {"keywords": search_kw, "city": city.split("-")[-1].strip(), "citylimit": "true"},
        )
        if mcp_text:
            return f"以下是来自高德 MCP 的 {city} 景点搜索结果：\n{mcp_text}"
    except Exception as mcp_err:
        print(f"⚠️  [AttractionSource] 高德 MCP 景点搜索也失败 ({city}): {mcp_err}")

    return f"未能从外部接口获取 {city} 的实时景点列表，请结合旅行常识安排 {city} 代表性景点。"


async def fetch_city_attractions(
    city: str,
    preferences: List[str],
    language: str = "zh",
) -> AttractionResearchResult:
    """统一景点调研入口：有有效小红书 Cookie 时优先增强，否则自动降级至高德官方 POI。"""
    keywords = preferences[0] if preferences else "景点"
    warnings: List[str] = []
    settings = get_settings()

    if (settings.xhs_cookie or "").strip():
        try:
            from ..services.xhs_service import search_xhs_attractions

            xhs_text = await asyncio.to_thread(
                search_xhs_attractions, city, keywords, language
            )
            # 若小红书成功提纯出有效数据，直接返回
            if (
                xhs_text
                and "降级回常规处理" not in xhs_text
                and "未在小红书检索到" not in xhs_text
            ):
                return AttractionResearchResult(
                    city=city,
                    source="xhs",
                    summary_text=xhs_text,
                )
            warnings.append(f"{city}: 小红书未返回有效景点，已降级为高德 POI")
        except Exception as e:
            warn_msg = f"{city}: 小红书取数不可用（{e}），已自动降级为高德官方 POI"
            print(f"⚠️  [AttractionSource] {warn_msg}")
            warnings.append(warn_msg)
    else:
        warnings.append(f"{city}: 未配置 XHS_COOKIE，直接使用高德官方 POI（零 Cookie 模式）")

    amap_text = await _fetch_amap_attractions(city, keywords)
    return AttractionResearchResult(
        city=city,
        source="amap",
        summary_text=amap_text,
        warnings=warnings,
    )
