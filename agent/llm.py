"""
Shared Groq LLM invocation helper with model fallback chain and BYOK support.
"""

import os
from typing import Optional
from langchain_groq import ChatGroq
from dotenv import load_dotenv

load_dotenv()

DEFAULT_MODELS = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
]


class MissingAPIKeyError(RuntimeError):
    """Raised when a required API key is not configured."""


def get_groq_api_key(override_key: Optional[str] = None) -> str:
    """Resolve Groq API key from override or environment."""
    key = (override_key or os.getenv("GROQ_API_KEY") or "").strip()
    if not key:
        raise MissingAPIKeyError(
            "GROQ_API_KEY is not set. Add it to your .env file, deployment environment, "
            "or enter it in the API Keys panel."
        )
    return key


def invoke_groq(
    messages: list[dict],
    temperature: float = 0.2,
    max_tokens: int = 2048,
    api_key: Optional[str] = None,
    models: Optional[list[str]] = None,
) -> tuple[str, str]:
    """
    Invoke Groq chat completion with automatic model fallback.

    Returns:
        Tuple of (response_text, model_used).
    """
    resolved_key = get_groq_api_key(api_key)
    model_chain = models or DEFAULT_MODELS
    last_error: Optional[Exception] = None

    for model_name in model_chain:
        try:
            # GPT-OSS counts reasoning tokens against the completion budget.
            oss = model_name.startswith("openai/gpt-oss-")
            llm = ChatGroq(
                model=model_name,
                temperature=temperature,
                max_tokens=max_tokens + 512 if oss else max_tokens,
                reasoning_effort="low" if oss else None,
                model_kwargs={"include_reasoning": False} if oss else {},
                timeout=35,
                max_retries=0,
                api_key=resolved_key,
            )
            response = llm.invoke(messages)
            answer = response.content.strip()
            if not answer:
                raise RuntimeError("Empty completion")
            return answer, model_name
        except Exception as exc:
            last_error = exc
            err_lower = str(exc).lower()
            if "invalid_api_key" in err_lower or "401" in err_lower:
                raise RuntimeError("Invalid GROQ_API_KEY. Please verify your key.") from exc
            continue

    raise RuntimeError("Groq could not generate a reply. Try again shortly.") from last_error
