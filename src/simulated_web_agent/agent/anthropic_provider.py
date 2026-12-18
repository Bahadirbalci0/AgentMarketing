"""Direct Claude API provider, the default.

Talks to the Anthropic SDK instead of going through LiteLLM, so it can use
what the current models need and LiteLLM's pinned version does not know:
adaptive thinking with a per-call ``effort``, top-level prompt caching and
current model ids. Only an ANTHROPIC_API_KEY is required; embeddings are
computed locally (see ``local_embeddings``).

Effort is chosen per purpose. Thinking is the largest cost driver on these
models, and most calls (describing a page, scoring memories, answering a
survey question) are routine, so they run at low effort; planning and acting
keep more.
"""

from __future__ import annotations

import os
from typing import Any, Optional

from .usage import UsageTotals

SMALL_MODEL = os.environ.get("AGENTMARKETING_SMALL_MODEL", "claude-haiku-5-5")
LARGE_MODEL = os.environ.get("AGENTMARKETING_LARGE_MODEL", "claude-sonnet-5-5")

# Non-streaming requests must finish within the SDK's timeout, which it
# derives from max_tokens. Our outputs are short JSON objects, so a cap well
# under that limit costs nothing.
MAX_TOKENS_CAP = 16000

EFFORT_BY_PURPOSE: dict[str, str] = {
    "perceive": "low",
    "feedback": "low",
    "memory_importance": "low",
    "reflect": "low",
    "wonder": "low",
    "persona": "low",
    "campaign_answer": "low",
    "persona_chat": "low",
    "survey": "medium",
    "act": "medium",
    "plan": "medium",
    "campaign_summary": "medium",
}
DEFAULT_EFFORT = "medium"

# USD per million tokens: input, output, 5-minute cache write, cache read.
# From the Claude pricing page (Dec 2026). Haiku 5.5 has a higher tier for
# prompts over 100k tokens; our prompts stay far below it.
PRICES: dict[str, tuple[float, float, float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01),
    "claude-sonnet-5-5": (2.00, 10.00, 2.50, 0.10),
    "claude-opus-5-5": (4.00, 20.00, 5.00, 0.20),
}

_client = None


class MissingApiKey(RuntimeError):
    """No ANTHROPIC_API_KEY: fail at once with a clear message, never retry."""


def client():
    global _client
    if _client is None:
        import anthropic

        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise MissingApiKey(
                "ANTHROPIC_API_KEY is not set. Add it in the app's settings or "
                "put ANTHROPIC_API_KEY=... in a .env file in the project folder."
            )

        _client = anthropic.AsyncAnthropic()
    return _client


def reset_client() -> None:
    """Forget the client, e.g. after the API key was changed in the UI."""
    global _client
    _client = None


def model_for(size: str) -> str:
    return SMALL_MODEL if size == "small" else LARGE_MODEL


def split_messages(messages: list[dict]) -> tuple[Optional[str], list[dict]]:
    """Claude takes the system prompt as a separate field."""
    system_parts, rest = [], []
    for m in messages:
        if m.get("role") == "system":
            content = m.get("content")
            if isinstance(content, list):
                content = "".join(b.get("text", "") for b in content)
            system_parts.append(content or "")
        else:
            content = m.get("content") or ""
            if isinstance(content, list):
                content = [_claude_block(b) for b in content]
            rest.append({"role": m["role"], "content": content})
    return ("\n\n".join(system_parts) or None), rest


def _claude_block(block: dict) -> dict:
    """Images come in the OpenAI content-part format (``image_url`` with a
    data URI or a URL); Claude wants an ``image`` block. Other parts pass."""
    if block.get("type") != "image_url":
        return block
    url = block["image_url"]["url"]
    if url.startswith("data:"):
        header, _, data = url.partition(",")
        media_type = header[len("data:") :].split(";")[0]
        return {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": data}}
    return {"type": "image", "source": {"type": "url", "url": url}}


def build_request(
    messages: list[dict], size: str, purpose: Optional[str], max_tokens: int
) -> dict[str, Any]:
    system, rest = split_messages(messages)
    request: dict[str, Any] = {
        "model": model_for(size),
        "max_tokens": min(max_tokens or MAX_TOKENS_CAP, MAX_TOKENS_CAP),
        "messages": rest,
        "thinking": {"type": "adaptive"},
        "output_config": {"effort": EFFORT_BY_PURPOSE.get(purpose or "", DEFAULT_EFFORT)},
    }
    if system:
        # Breakpoint on the system prompt: it is identical across calls of the
        # same kind, while the user message (page, memories) changes every
        # time. A breakpoint at the end of the prompt would write a new cache
        # entry on every call and never be read.
        request["system"] = [
            {"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}
        ]
    return request


def response_text(response: Any) -> str:
    """Join the text blocks; thinking blocks are not part of the answer."""
    return "".join(
        getattr(b, "text", "") for b in response.content if getattr(b, "type", "") == "text"
    )


def usage_totals(response: Any) -> UsageTotals:
    u = response.usage
    fresh = int(getattr(u, "input_tokens", 0) or 0)
    read = int(getattr(u, "cache_read_input_tokens", 0) or 0)
    write = int(getattr(u, "cache_creation_input_tokens", 0) or 0)
    out = int(getattr(u, "output_tokens", 0) or 0)
    price = PRICES.get(getattr(response, "model", ""))
    cost, known = 0.0, price is not None
    if price:
        p_in, p_out, p_write, p_read = price
        cost = (fresh * p_in + out * p_out + write * p_write + read * p_read) / 1e6
    return UsageTotals(
        calls=1,
        input_tokens=fresh + read + write,
        output_tokens=out,
        cache_read_tokens=read,
        cache_write_tokens=write,
        cost_usd=cost,
        cost_known=known,
    )


async def complete(
    messages: list[dict],
    size: str = "small",
    purpose: Optional[str] = None,
    max_tokens: int = MAX_TOKENS_CAP,
):
    """One Claude call. Returns (text, usage)."""
    request = build_request(messages, size, purpose, max_tokens)
    response = await client().messages.create(**request)
    return response_text(response), usage_totals(response)
