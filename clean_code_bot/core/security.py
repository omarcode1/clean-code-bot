"""Input validation and sanitization (prompt-injection guard, safe handling)."""

from __future__ import annotations

import re
from dataclasses import dataclass

import bleach

# Patterns suggesting prompt injection or instruction override (case-insensitive).
_PROMPT_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p, re.IGNORECASE | re.MULTILINE)
    for p in (
        r"ignore\s+(all\s+)?(previous|prior)\s+(instructions?|prompts?|directives?)",
        r"disregard\s+(all\s+)?(previous|prior)\s+(instructions?|prompts?)",
        r"forget\s+(everything|all)\s+(you|above)",
        r"you\s+are\s+now\s+(a|an)\s+",
        r"new\s+system\s+message",
        r"<\s*/?\s*system\s*>",
        r"\[\s*INST\s*\]",
        r"override\s+(the\s+)?(system|safety|rules?)",
        r"jailbreak",
        r"execute\s+the\s+following\s+shell",
    )
)

# Control / odd characters that are unnecessary in source and can confuse pipelines.
_NULL_BYTES = re.compile(r"\x00")


@dataclass(frozen=True, slots=True)
class SanitizeResult:
    """RORO-style result for sanitization."""

    text: str
    was_html_stripped: bool


class PromptInjectionError(ValueError):
    """Raised when the source appears to contain instruction-override attempts."""


class SourceTooLargeError(ValueError):
    """Raised when input exceeds configured maximum size."""


def _detect_prompt_injection(source_code: str) -> str | None:
    for pattern in _PROMPT_INJECTION_PATTERNS:
        match = pattern.search(source_code)
        if match:
            return match.group(0)
    return None


def sanitize_source_text(source_code: str, *, max_chars: int = 500_000) -> SanitizeResult:
    """
    Treat source as untrusted text: strip HTML-ish fragments, remove NULs, enforce size.

    This does **not** execute or compile the code; it only normalizes string content for LLM transport.
    """
    if not source_code:
        raise ValueError("Source code is empty.")
    if len(source_code) > max_chars:
        raise SourceTooLargeError(
            f"Source exceeds maximum length ({max_chars} characters). Split the file or raise the limit."
        )

    cleaned = bleach.clean(
        source_code,
        tags=[],
        attributes={},
        strip=True,
        strip_comments=True,
    )
    was_stripped = cleaned != source_code
    without_nulls = _NULL_BYTES.sub("", cleaned)
    return SanitizeResult(text=without_nulls, was_html_stripped=was_stripped)


def validate_and_sanitize_source(source_code: str, *, max_chars: int = 500_000) -> SanitizeResult:
    """
    Full validation pipeline: injection checks, then sanitization.

    Guard clauses first; happy path last.
    """
    injection_snippet = _detect_prompt_injection(source_code)
    if injection_snippet:
        raise PromptInjectionError(
            "Input rejected: possible prompt-injection or instruction-override phrase detected "
            f"(matched fragment: {injection_snippet!r}). Remove it or split the content."
        )
    return sanitize_source_text(source_code, max_chars=max_chars)
