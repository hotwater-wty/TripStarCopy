"""从用户需求 + 生成行程中提取稳定旅行偏好并打分（基于 LangChain 结构化输出）"""

from __future__ import annotations

import json
import os
import re
from typing import List, Tuple

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from ..llm import extract_text_content, get_chat_model, get_llm_config
from . import logger
from .memory_manager import MIN_INIT_WEIGHT


class ExtractedPreferenceItem(BaseModel):
    """单条稳定旅行偏好。"""

    content: str = Field(..., description="简洁的长期稳定旅行偏好描述")
    score: float = Field(..., ge=0.0, le=10.0, description="重要性分数（0~10）")


class PreferenceExtractionResult(BaseModel):
    """偏好提取顶层包装模型（OpenAI 结构化输出要求顶层为 Object）。"""

    preferences: List[ExtractedPreferenceItem] = Field(
        default_factory=list,
        description="提取出的稳定偏好列表；无稳定偏好时返回空列表",
    )


EXTRACT_PROMPT = """你需要从用户出行需求和最终生成的旅行行程中，提炼用户稳定旅行偏好。
规则：
1. 只提取长期稳定偏好，临时目的地、单次短期安排不要提取
2. 每条偏好附带重要性分数（0~10），分数越高代表用户长期习惯越强
3. 没有稳定偏好返回空列表

用户原始需求：
{user_query}
生成行程内容：
{trip_content}
"""


class PreferenceExtractor:
    """行程结束后调用 LLM 提取偏好，返回 (内容, 分数) 列表。"""

    async def extract_preferences(
        self, user_query: str, trip_content: str
    ) -> List[Tuple[str, float]]:
        cfg = get_llm_config()
        if not cfg["api_key"]:
            logger.warning("[ExtractPrefs] LLM API Key 未配置，跳过偏好提取")
            return []

        timeout = int(os.getenv("LLM_TIMEOUT", "120"))
        llm = get_chat_model(temperature=0.2, timeout=timeout, max_tokens=800)

        prompt = EXTRACT_PROMPT.format(
            user_query=user_query,
            trip_content=trip_content[:6000],
        )
        messages = [
            SystemMessage(content="你是一个旅行偏好分析助手。"),
            HumanMessage(content=prompt),
        ]

        raw_result = await self._invoke_with_fallback(llm, messages)
        logger.debug(f"[ExtractRawPrefs] raw count={len(raw_result)}")

        filtered: List[Tuple[str, float]] = []
        for content, score in raw_result:
            if score < MIN_INIT_WEIGHT:
                logger.info(
                    f"[PrefFilterDrop] score={score:.2f} < limit {MIN_INIT_WEIGHT}, content={content}"
                )
            else:
                filtered.append((content, score))
        logger.info(f"[ExtractPrefs] after filter keep={len(filtered)}")
        return filtered

    async def _invoke_with_fallback(
        self, llm, messages
    ) -> List[Tuple[str, float]]:
        """优先使用 LangChain with_structured_output，失败时降级为文本 JSON 解析。"""
        try:
            structured_llm = llm.with_structured_output(
                PreferenceExtractionResult,
                method="function_calling",
            )
            result = await structured_llm.ainvoke(messages)
            if isinstance(result, PreferenceExtractionResult):
                return [
                    (item.content.strip(), float(item.score))
                    for item in result.preferences
                    if item.content.strip()
                ]
        except Exception as e:
            logger.warning(f"[ExtractPrefs] 结构化输出失败，降级为纯文本 JSON 解析: {e}")

        try:
            fallback_messages = [
                SystemMessage(
                    content=(
                        "你是一个旅行偏好分析助手，只输出纯 JSON，不要输出任何额外文字。"
                        '格式示例：{"preferences": [{"content": "偏爱小众自然景点", "score": 7.2}]}'
                    )
                ),
                messages[-1],
            ]
            response = await llm.ainvoke(fallback_messages)
            text = extract_text_content(response).strip()
        except Exception as e:
            logger.warning(f"[ExtractPrefsFailed] LLM 降级调用失败: {e}")
            return []

        return self._parse_fallback_json(text)

    @staticmethod
    def _parse_fallback_json(text: str) -> List[Tuple[str, float]]:
        """解析降级文本 JSON（兼容对象包装和裸数组两种格式）。"""
        cleaned = re.sub(r"^```(?:json)?\s*", "", text)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        try:
            parsed = json.loads(cleaned)
        except Exception:
            match = re.search(r"(\{[\s\S]*\}|\[[\s\S]*\])", cleaned)
            if not match:
                logger.warning(f"[ExtractPrefsFailed] JSON 解析失败, raw={text[:200]}")
                return []
            try:
                parsed = json.loads(match.group(1))
            except Exception as e:
                logger.warning(f"[ExtractPrefsFailed] JSON 解析失败: {e}, raw={text[:200]}")
                return []

        items = parsed.get("preferences", []) if isinstance(parsed, dict) else parsed
        result: List[Tuple[str, float]] = []
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict):
                continue
            content = str(item.get("content", "")).strip()
            try:
                score = float(item.get("score", 0))
            except (TypeError, ValueError):
                score = 0.0
            if content:
                result.append((content, score))
        return result
