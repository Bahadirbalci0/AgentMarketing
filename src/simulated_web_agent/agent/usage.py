"""Token and cost accounting for every LLM call.

Every chat and embedding call goes through ``gpt.async_chat`` / ``gpt.chat`` /
``gpt.embed_text``, which record the provider's reported usage here. The
ledger answers "where did the tokens go?" per purpose (perceive, plan,
memory_importance, ...), which is what any cost optimisation has to be
measured against.
"""

from __future__ import annotations

import json
import logging
import re
import threading
from collections import defaultdict
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)


class BudgetExceeded(RuntimeError):
    """Raised before a model call once the run's spending limit is reached."""


class CostUnknown(BudgetExceeded):
    """A call's price could not be worked out, so a spending limit cannot be
    enforced. Subclass of BudgetExceeded so runs stop and keep what they have."""


# USD per million tokens: input, output, cached input. Used when LiteLLM has no
# price for a model, and for cost estimates before a run.
# Sources: developers.openai.com/api/docs/pricing (standard tier, short
# context). gpt-6.2-sol was confirmed from a single source only; check it.
OPENAI_PRICES: dict[str, tuple[float, float, float]] = {
    "gpt-6.1-terra": (1.00, 5.00, 0.05),
    "gpt-6.2-sol": (2.00, 10.00, 0.10),
}

_SNAPSHOT_SUFFIX = re.compile(r"-(\d{4}-\d{2}-\d{2}|\d{8})$")


def base_model_name(name: str) -> str:
    """'openai/gpt-6.1-terra-2026-10-26' -> 'gpt-6.1-terra'."""
    name = (name or "").strip().lower().rsplit("/", 1)[-1]
    return _SNAPSHOT_SUFFIX.sub("", name)


def table_cost(model: str, prompt_tokens: int, completion_tokens: int, cached_tokens: int) -> Optional[float]:
    """Cost from OPENAI_PRICES, or None if the model is not in it. OpenAI
    counts cached tokens inside prompt_tokens."""
    price = OPENAI_PRICES.get(base_model_name(model))
    if price is None:
        return None
    p_in, p_out, p_cached = price
    cached = min(cached_tokens, prompt_tokens)
    return ((prompt_tokens - cached) * p_in + cached * p_cached + completion_tokens * p_out) / 1_000_000


@dataclass
class UsageTotals:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    cost_usd: float = 0.0
    cost_known: bool = True

    def add(self, other: "UsageTotals") -> None:
        self.calls += other.calls
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.cache_read_tokens += other.cache_read_tokens
        self.cache_write_tokens += other.cache_write_tokens
        self.cost_usd += other.cost_usd
        self.cost_known = self.cost_known and other.cost_known


def _get(obj: Any, name: str, default: Any = 0) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        value = obj.get(name, default)
    else:
        value = getattr(obj, name, default)
    return default if value is None else value


def usage_from_response(response: Any) -> UsageTotals:
    """Read token counts from a LiteLLM response, whatever the provider."""
    usage = _get(response, "usage", None)
    prompt_tokens = int(_get(usage, "prompt_tokens"))
    completion_tokens = int(_get(usage, "completion_tokens"))

    # Anthropic / Bedrock report cache tokens as separate fields; OpenAI reports
    # cached tokens inside prompt_tokens_details. LiteLLM exposes both shapes.
    cache_read = int(_get(usage, "cache_read_input_tokens"))
    if not cache_read:
        details = _get(usage, "prompt_tokens_details", None)
        cache_read = int(_get(details, "cached_tokens"))
    cache_write = int(_get(usage, "cache_creation_input_tokens"))

    cost = 0.0
    cost_known = True
    try:
        from litellm import completion_cost

        cost = float(completion_cost(completion_response=response) or 0.0)
        if cost == 0.0 and (prompt_tokens or completion_tokens):
            raise ValueError("no price")  # LiteLLM knows the name but not the price
    except Exception:  # unknown model price, mocked response, ...
        # OpenAI often answers with a dated snapshot name the price list
        # does not have; fall back to our own table.
        fallback = table_cost(
            str(_get(response, "model", "") or ""), prompt_tokens, completion_tokens, cache_read
        )
        cost, cost_known = (fallback, True) if fallback is not None else (0.0, False)

    return UsageTotals(
        calls=1,
        input_tokens=prompt_tokens,
        output_tokens=completion_tokens,
        cache_read_tokens=cache_read,
        cache_write_tokens=cache_write,
        cost_usd=cost,
        cost_known=cost_known,
    )


@dataclass
class UsageLedger:
    by_purpose: dict[str, UsageTotals] = field(
        default_factory=lambda: defaultdict(UsageTotals)
    )
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def record(self, purpose: Optional[str], totals: UsageTotals) -> None:
        with self._lock:
            self.by_purpose[purpose or "other"].add(totals)

    def total(self) -> UsageTotals:
        out = UsageTotals()
        with self._lock:
            for t in self.by_purpose.values():
                out.add(t)
        return out

    def reset(self) -> None:
        with self._lock:
            self.by_purpose.clear()

    def to_dict(self) -> dict:
        with self._lock:
            purposes = {k: asdict(v) for k, v in sorted(self.by_purpose.items())}
        return {"total": asdict(self.total()), "by_purpose": purposes}

    def summary(self) -> str:
        data = self.to_dict()
        lines = [
            f"{'purpose':<20}{'calls':>7}{'input':>11}{'cached':>10}{'output':>10}{'cost $':>10}"
        ]
        for name, t in list(data["by_purpose"].items()) + [("TOTAL", data["total"])]:
            cost = f"{t['cost_usd']:.4f}" if t["cost_known"] else "?"
            lines.append(
                f"{name:<20}{t['calls']:>7}{t['input_tokens']:>11}"
                f"{t['cache_read_tokens']:>10}{t['output_tokens']:>10}{cost:>10}"
            )
        return "\n".join(lines)

    def write(self, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        logger.info("Usage written to %s\n%s", path, self.summary())


class _Ledgers:
    """Records each call in the process-wide ledger and, when set, in the
    ledger of the persona session that made it (concurrent sessions each run
    in their own asyncio task, so a ContextVar keeps them apart)."""

    def __init__(self) -> None:
        self.total = UsageLedger()
        # Spending limit in USD for the whole process (None = no limit).
        self.budget_usd: Optional[float] = None
        # Set by the app for the current job; config files then leave it alone.
        self.budget_override: Optional[float] = None
        self.session: ContextVar[Optional[UsageLedger]] = ContextVar(
            "usage_session_ledger", default=None
        )

    def start_job(self, budget_usd: Optional[float]) -> None:
        """Start counting from zero for one job with its own spending limit."""
        self.total.reset()
        self.budget_override = budget_usd
        self.budget_usd = budget_usd

    def record(self, purpose: Optional[str], totals: UsageTotals) -> None:
        self.total.record(purpose, totals)
        session = self.session.get()
        if session is not None:
            session.record(purpose, totals)
        if not totals.cost_known and self.budget_usd is not None:
            # Counting this call as free would let a run pass its limit unseen.
            raise CostUnknown(
                "The price of the model in use is unknown, so the spending limit "
                "cannot be enforced. Run stopped."
            )

    def spent_usd(self) -> float:
        return self.total.total().cost_usd

    def check_budget(self) -> None:
        if self.budget_usd is not None and self.spent_usd() >= self.budget_usd:
            raise BudgetExceeded(
                f"Spending limit of ${self.budget_usd:.2f} reached "
                f"(spent ${self.spent_usd():.4f})"
            )

    def start_session(self) -> UsageLedger:
        session = UsageLedger()
        self.session.set(session)
        return session


ledger = _Ledgers()
