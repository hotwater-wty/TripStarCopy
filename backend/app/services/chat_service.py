"""AI 行程问答服务（基于 LangChain 1.x ChatModel）

将当前旅行计划作为上下文注入标准消息序列，实现针对行程的智能伴游问答。
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

import httpx
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage

from ..llm import extract_text_content, get_chat_model, get_llm_config

SYSTEM_PROMPT = """你是一个专业且贴心的私人旅行管家「旅途星辰AI」。

你当前正在为用户提供关于一份 **已生成的旅行计划** 的答疑服务。
用户可能会问你关于行程中的景点、酒店、餐饮、天气、交通、门票、费用等任何细节问题。

请根据下方提供的【当前旅行计划】JSON 上下文来回答用户的问题。
回答规则：
1. 如果行程数据中包含相关信息，请精确引用并给出详细回答。
2. 如果行程数据中没有明确信息，可以基于常识进行合理推断，但需说明"行程中未提供该信息，以下是建议"。
3. 回答要有温度、条理清晰，适当使用 emoji 增加亲切感 🌟。
4. 回答尽量简洁，控制在200字以内，除非用户要求详细展开。
5. 使用中文回答。"""


def _build_context_message(trip_plan_dict: Dict[str, Any]) -> str:
    """将旅行计划序列化为上下文消息文本。"""
    return f"【当前旅行计划】\n```json\n{json.dumps(trip_plan_dict, ensure_ascii=False, indent=2)}\n```"


def build_chat_messages(
    message: str,
    trip_plan_dict: Dict[str, Any],
    history: Optional[List[Dict[str, str]]] = None,
) -> List[BaseMessage]:
    """将业务入参组装为 LangChain 标准消息列表。"""
    messages: List[BaseMessage] = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=_build_context_message(trip_plan_dict)),
    ]

    for item in history or []:
        role = (item.get("role") or "user").strip().lower()
        content = item.get("content", "")
        if role == "assistant":
            messages.append(AIMessage(content=content))
        else:
            messages.append(HumanMessage(content=content))

    messages.append(HumanMessage(content=message))
    return messages


async def chat_with_trip_context(
    message: str,
    trip_plan_dict: Dict[str, Any],
    history: Optional[List[Dict[str, str]]] = None,
) -> str:
    """使用 LangChain ChatModel 回答关于当前行程的用户提问。"""
    llm_config = get_llm_config()
    if not llm_config["api_key"]:
        return "抱歉，AI 服务尚未配置 API Key，请先在设置页面中完成配置。"

    chat_timeout = int(os.getenv("LLM_TIMEOUT", "120"))
    llm = get_chat_model(temperature=0.7, timeout=chat_timeout, max_tokens=1024)
    messages = build_chat_messages(message, trip_plan_dict, history)

    try:
        response = await llm.ainvoke(messages)
        reply = extract_text_content(response).strip()
        return reply or "抱歉，暂时没有生成有效回复，请换一种方式提问 🙏"
    except httpx.HTTPStatusError as e:
        print(f"❌ LLM API 返回错误: {e.response.status_code} - {e.response.text}")
        return f"抱歉，AI 服务暂时出现问题 (HTTP {e.response.status_code})，请稍后重试 🙏"
    except httpx.TimeoutException:
        print("❌ LLM API 请求超时")
        return "抱歉，AI 回复超时了，请稍后再试 ⏳"
    except Exception as e:
        print(f"❌ LLM 调用异常: {e}")
        return "抱歉，AI 出现了意外错误，请稍后重试 🙏"
