"""LLM-backed refactoring with delimiter-based code extraction."""

from __future__ import annotations

import re
from typing import Literal, NotRequired, TypedDict

from openai import APIConnectionError, APIStatusError, OpenAI, RateLimitError

from clean_code_bot.utils.prompt_templates import (
    REFINED_BEGIN,
    REFINED_END,
    build_cot_user_message,
    build_system_message,
)

_DEFAULT_MODELS: dict[Literal["openai", "groq"], str] = {
    "openai": "gpt-4o-mini",
    "groq": "llama-3.3-70b-versatile",
}

_GROQ_BASE_URL = "https://api.groq.com/openai/v1"


class RefactorInput(TypedDict):
    source_code: str
    api_key: str
    provider: Literal["openai", "groq"]
    model: NotRequired[str | None]


class RefactorOutput(TypedDict):
    refined_code: str
    raw_text: str


def _make_client(*, api_key: str, provider: Literal["openai", "groq"]) -> OpenAI:
    if provider == "groq":
        return OpenAI(api_key=api_key, base_url=_GROQ_BASE_URL)
    return OpenAI(api_key=api_key)


def _extract_delimited_code(raw_text: str) -> str | None:
    pattern = re.compile(
        re.escape(REFINED_BEGIN) + r"\s*(.*?)\s*" + re.escape(REFINED_END),
        re.DOTALL,
    )
    match = pattern.search(raw_text)
    if not match:
        return None
    return match.group(1).strip()


def _extract_markdown_python(raw_text: str) -> str | None:
    blocks = re.findall(r"```(?:python|py)\s*\n(.*?)```", raw_text, re.DOTALL | re.IGNORECASE)
    if not blocks:
        return None
    return blocks[-1].strip()


def _parse_refined_code(raw_text: str) -> str:
    direct = _extract_delimited_code(raw_text)
    if direct:
        return direct
    fallback = _extract_markdown_python(raw_text)
    if fallback:
        return fallback
    stripped = raw_text.strip()
    if stripped:
        return stripped
    raise ValueError("Model returned empty content; cannot extract refined code.")


def refactor_source(payload: RefactorInput) -> RefactorOutput:
    """
    Call the configured LLM with CoT prompts and return extracted Python.

    RORO: receives a structured dict, returns a structured dict.
    """
    source_code = payload["source_code"]
    api_key = payload["api_key"]
    provider = payload["provider"]
    model = payload.get("model") or _DEFAULT_MODELS[provider]

    if not api_key.strip():
        raise ValueError("API key is empty.")

    client = _make_client(api_key=api_key, provider=provider)
    system_msg = build_system_message()
    user_msg = build_cot_user_message(source_code=source_code)

    try:
        completion = client.chat.completions.create(
            model=model,
            temperature=0.2,
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": user_msg},
            ],
        )
    except RateLimitError as exc:
        raise RuntimeError(
            "Rate limited by the provider. Retry after backoff or upgrade your API plan."
        ) from exc
    except APIConnectionError as exc:
        raise RuntimeError(
            "Could not reach the API. Check network connectivity, firewall, and base URL."
        ) from exc
    except APIStatusError as exc:
        raise RuntimeError(
            f"API returned an error status ({getattr(exc, 'status_code', 'unknown')}). "
            "Verify the model name, API key, and provider."
        ) from exc

    choice = completion.choices[0].message
    raw_text = (choice.content or "").strip()
    refined = _parse_refined_code(raw_text)
    return RefactorOutput(refined_code=refined, raw_text=raw_text)
