"""Build a panel of distinct, realistic personas from an audience description.

Each persona gets an adopter segment drawn from Rogers' diffusion of
innovations shares (2.5% innovators, 13.5% early adopters, 34% early
majority, 34% late majority, 16% laggards). Language models asked to imagine
customers tend to invent enthusiasts; fixing the segment mix up front keeps
the panel closer to a real market, where most people are not eager to try
something new.
"""

from __future__ import annotations

import asyncio
import json
import random
from typing import Awaitable, Callable, Optional

from ..agent import gpt
from .study import Study

SEGMENTS = [
    ("innovator", 0.025),
    ("early_adopter", 0.135),
    ("early_majority", 0.34),
    ("late_majority", 0.34),
    ("laggard", 0.16),
]
BATCH_SIZE = 8

SYSTEM = """You create realistic, distinct consumer personas for market research.

Rules:
- Every persona must belong to the target audience described, and match the adopter segment given for its slot.
- Make them concretely different: age, gender, city, job, income, household, daily habits, media use, spending style.
- Be realistic about money: incomes and budgets typical for the country, in the given currency.
- Adopter segments: innovator = seeks new things, accepts risk; early_adopter = opinion leader, tries early if useful; early_majority = deliberate, waits for proof; late_majority = skeptical, price-sensitive, buys when it is the norm; laggard = resists change, buys only when necessary.
- Do not make everyone interested in the product. Many real people in an audience would not buy.
- Write every text field in {language_name}.

Return JSON only:
{{"personas": [{{"slot": <slot number>, "name": str, "age": int, "gender": str, "city": str, "occupation": str, "monthly_income": str, "household": str, "habits": str, "media": str, "spending_style": str, "attitude_to_category": str}}]}}"""


def assign_segments(n: int, seed: int) -> list[str]:
    """Deterministic segment mix that matches the shares as closely as n allows."""
    counts = {name: int(share * n) for name, share in SEGMENTS}
    remainders = sorted(
        SEGMENTS, key=lambda s: (s[1] * n) - int(s[1] * n), reverse=True
    )
    for name, _ in remainders[: n - sum(counts.values())]:
        counts[name] += 1
    slots = [name for name, _ in SEGMENTS for _ in range(counts[name])]
    random.Random(seed).shuffle(slots)
    return slots


async def build_panel(
    study: Study,
    chat: Callable[..., Awaitable[str]] = None,
    on_progress: Optional[Callable[[int, int], None]] = None,
) -> list[dict]:
    chat = chat or gpt.async_chat
    segments = assign_segments(study.personas, study.seed)
    language_name = "Turkish" if study.language == "tr" else "English"
    system = SYSTEM.format(language_name=language_name)
    batches = [
        list(range(i, min(i + BATCH_SIZE, len(segments))))
        for i in range(0, len(segments), BATCH_SIZE)
    ]
    done = 0

    async def one_batch(slot_ids: list[int]) -> list[dict]:
        nonlocal done
        request = {
            "target_audience": study.audience,
            "country": study.country,
            "currency": study.currency,
            "product_category": study.category or study.product_name,
            "slots": [{"slot": i, "adopter_segment": segments[i]} for i in slot_ids],
        }
        raw = await chat(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(request, ensure_ascii=False)},
            ],
            json_mode=True,
            purpose="persona",
        )
        by_slot = {}
        for p in json.loads(raw).get("personas", []):
            if isinstance(p, dict) and p.get("slot") in slot_ids:
                by_slot[p["slot"]] = p
        personas = []
        for i in slot_ids:
            p = by_slot.get(i) or {"name": f"Persona {i + 1}"}
            p["id"] = i
            p["segment"] = segments[i]
            personas.append(p)
        done += len(slot_ids)
        if on_progress:
            on_progress(done, len(segments))
        return personas

    results = await asyncio.gather(*[one_batch(b) for b in batches])
    return [p for batch in results for p in batch]
