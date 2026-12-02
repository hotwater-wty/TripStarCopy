"""统一 LLM 工厂（LangChain 1.5 init_chat_model）

职责：
1. 收口全项目散落的 LLM 配置读取逻辑，实时响应前端设置页热更新。
2. 固定 model_provider="openai"，兼容火山方舟 / DeepSeek / 通义 / OneAPI 等 OpenAI 兼容网关。
3. 强制禁用 httpx 系统代理（trust_env=False）并支持按场景动态覆盖 timeout / temperature / max_tokens。
"""

from __future__ import annotations

import os
from typing import Any, Dict, Optional

import httpx
from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel

from ..config import get_settings

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


def clear_system_proxy_env() -> None:
    """清理系统级代理环境变量，避免国内 LLM / 高德 / 小红书服务误继承代理配置。"""
    for key in (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
    ):
        os.environ.pop(key, None)


def get_llm_config() -> Dict[str, Any]:
    """实时读取当前运行时 LLM 配置，支持前端 PUT /api/settings 热更新。"""
    settings = get_settings()

    api_key = (
        settings.openai_api_key
        or os.getenv("LLM_API_KEY")
        or os.getenv("OPENAI_API_KEY")
        or ""
    )
    base_url = (
        settings.openai_base_url
        or os.getenv("LLM_BASE_URL")
        or os.getenv("OPENAI_BASE_URL")
        or "https://api.openai.com/v1"
    )
    model = (
        settings.openai_model
        or os.getenv("LLM_MODEL_ID")
        or os.getenv("OPENAI_MODEL")
        or "gpt-4"
    )
    timeout = int(os.getenv("LLM_TIMEOUT", "60"))

    return {
        "api_key": api_key.strip(),
        "base_url": base_url.rstrip("/"),
        "model": model.strip(),
        "timeout": timeout,
    }


def get_chat_model(
    *,
    temperature: float = 0.7,
    timeout: Optional[int] = None,
    max_tokens: Optional[int] = None,
    model: Optional[str] = None,
    streaming: bool = False,
) -> BaseChatModel:
    """构造 LangChain 1.x BaseChatModel（底层委托给 langchain_openai.ChatOpenAI）。

    说明：
    - 每次按调用场景构造轻量配置对象，避免全局单例在不同节点间争抢 temperature/timeout，
      也避免跨事件循环复用 httpx.AsyncClient 引发 RuntimeError。
    - 显式声明 model_provider="openai"，防止自定义模型名（如火山方舟 ep-xxxx）无法自动推断厂商。
    """
    clear_system_proxy_env()
    cfg = get_llm_config()

    effective_model = (model or cfg["model"]).strip()
    effective_timeout = timeout if timeout is not None else cfg["timeout"]

    kwargs: Dict[str, Any] = {
        "model": effective_model,
        "model_provider": "openai",
        "api_key": cfg["api_key"] or "missing-api-key",
        "base_url": cfg["base_url"],
        "temperature": temperature,
        "timeout": effective_timeout,
        "streaming": streaming,
        "default_headers": {"User-Agent": DEFAULT_USER_AGENT},
        "http_client": httpx.Client(timeout=effective_timeout, trust_env=False),
        "http_async_client": httpx.AsyncClient(
            timeout=effective_timeout,
            trust_env=False,
        ),
    }
    if max_tokens is not None:
        kwargs["max_tokens"] = max_tokens

    return init_chat_model(**kwargs)


def extract_text_content(message: Any) -> str:
    """安全提取 AIMessage 或字符串响应中的纯文本内容。"""
    if message is None:
        return ""
    if isinstance(message, str):
        return message
    content = getattr(message, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return "".join(parts)
    return str(content)


def reset_llm() -> None:
    """兼容设置页热重置钩子。

    新版 get_chat_model() 每次按需实时读取 get_settings()，天然热生效，无需清理缓存。
    """
    return None
