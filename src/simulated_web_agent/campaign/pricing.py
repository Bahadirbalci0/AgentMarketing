"""How much more or less a provider's models cost than the Claude defaults
the estimates were made for (Haiku 5.5 for routine calls, Sonnet 5.5 for
planning and summaries)."""

from __future__ import annotations

from ..agent import anthropic_provider
from ..agent.usage import OPENAI_PRICES

# The models gpt.py's routers use for each provider.
OPENAI_SMALL = "gpt-6.1-terra"
OPENAI_LARGE = "gpt-6.2-sol"


def _blend(price: tuple) -> float:
    # Routine calls read far more than they write: weight input 4:1.
    return (4 * price[0] + price[1]) / 5


def cost_factors(provider: str) -> tuple[float, float]:
    """(small model factor, large model factor) relative to Claude."""
    if provider != "openai":
        return 1.0, 1.0
    prices = anthropic_provider.PRICES
    haiku = prices.get(anthropic_provider.SMALL_MODEL, prices["claude-haiku-5-5"])
    sonnet = prices.get(anthropic_provider.LARGE_MODEL, prices["claude-sonnet-5-5"])
    return (
        _blend(OPENAI_PRICES[OPENAI_SMALL]) / _blend(haiku),
        _blend(OPENAI_PRICES[OPENAI_LARGE]) / _blend(sonnet),
    )
