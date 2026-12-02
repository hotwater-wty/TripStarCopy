"""LLM 服务兼容门面（实际实现已统一收口至 app/llm/factory.py）"""

from ..llm import (
    DEFAULT_USER_AGENT,
    clear_system_proxy_env,
    extract_text_content,
    get_chat_model,
    get_llm_config,
    reset_llm,
)

# 兼容别名
get_llm = get_chat_model

__all__ = [
    "DEFAULT_USER_AGENT",
    "clear_system_proxy_env",
    "extract_text_content",
    "get_chat_model",
    "get_llm",
    "get_llm_config",
    "reset_llm",
]
