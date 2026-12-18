"""Build a panel of distinct, realistic personas from an audience description.

Each persona gets an adopter segment drawn from Rogers' diffusion of
innovations shares (2.5% innovators, 13.5% early adopters, 34% early
majority, 34% late majority, 16% laggards). Language models asked to imagine
customers tend to invent enthusiasts; fixing the segment mix up front keeps
the panel closer to a real market, where most people are not eager to try
something new.

A study's customer_type picks consumer personas (individuals), decision-makers
in firms (businesses, with their own prompt and slots from business.py) or a
panel split between the two (both).
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import logging
import random
from typing import Awaitable, Callable, Optional

from ..agent import gpt
from ..agent.usage import BudgetExceeded
from . import business, demographics, grounding
from .study import Study

log = logging.getLogger(__name__)

SEGMENTS = [
    ("innovator", 0.025),
    ("early_adopter", 0.135),
    ("early_majority", 0.34),
    ("late_majority", 0.34),
    ("laggard", 0.16),
]
BATCH_SIZE = 8
ATTEMPTS = 2  # a batch that fails or skips slots is asked once more for those slots

# Batches are generated in parallel and cannot see each other, so left alone
# they converge on the same typical person. Each slot gets profile hints,
# spread evenly over the panel, to keep it varied.
AGE_BANDS = ["younger", "middle", "older"]
INCOME_BANDS = ["lower", "middle", "higher"]
GENDERS = ["woman", "man"]
GENDER_LABELS = {
    "tr": {"female": "Kadın", "male": "Erkek"},
    "en": {"female": "Woman", "male": "Man"},
}

SYSTEM = """You create realistic, distinct consumer personas for market research.

Rules:
- Every persona must belong to the target audience described, and match the adopter segment given for its slot.
- Make them concretely different: age, gender, city, job, income, household, daily habits, media use, spending style.
- Be realistic about money: incomes and budgets typical for the country, in the given currency.
- Adopter segments: innovator = seeks new things, accepts risk; early_adopter = opinion leader, tries early if useful; early_majority = deliberate, waits for proof; late_majority = skeptical, price-sensitive, buys when it is the norm; laggard = resists change, buys only when necessary.
- When a slot gives an exact age, gender or city, the persona must have exactly that age, gender and city.
- When a slot gives education, urbanisation or employment, the persona must match them, and education and settlement type must shape its occupation, income, household, habits and media. education: low = at most lower secondary school, medium = upper secondary or vocational school, high = university or other tertiary. urbanisation: city = a densely populated city, town = a town or suburb, rural = a village or rural area. employment: inactive = neither working nor looking for work (a student, retiree, homemaker or similar, fitting the age).
- If the request gives constraints, every persona must satisfy them.
- Otherwise follow each slot's profile hints: age_band is where the person sits in the audience's age range (younger, middle or older third); income_band is their income relative to this audience (lower, middle or higher third); gender_hint is their gender unless the audience itself specifies a gender.
- Do not make everyone interested in the product. Many real people in an audience would not buy.
- Write every text field in {language_name}.

Return JSON only:
{{"personas": [{{"slot": <slot number>, "name": str, "age": int, "gender": str, "city": str, "occupation": str, "monthly_income": str, "household": str, "habits": str, "media": str, "spending_style": str, "attitude_to_category": str}}]}}"""


BUSINESS_SYSTEM = """You create realistic, distinct business buyers for B2B market research. Each persona is one person who buys or uses products and services for their company.

Rules:
- Every company must plausibly be a customer described by the target audience, and every persona must match the adopter segment given for its slot.
- When a slot gives a sector, size class (number of employees), city or role, keep exactly that; invent everything else to fit. "0" employees means the owner works alone.
- Roles: owner = owner or general manager who decides and pays; purchasing = purchasing, finance or procurement manager who compares offers and needs approval above a spending limit; operations = the person who uses the product or service day to day (operations, logistics, e-commerce, office), who recommends but does not sign.
- Size shapes everything: firms with under 10 employees are run by the owner, with tight cash flow, little formal process and often few digital tools; firms with 10 or more have more process, several people in the decision and existing contracts.
- Be realistic about money: turnover and budgets typical for that sector and size in the country, in the given currency.
- Be honest about adoption: most firms already have a supplier, a tool or a manual way of doing this, and switching costs time, money and risk. Many would not switch for a small gain.
- Adopter segments: innovator = seeks new things, accepts risk; early_adopter = opinion leader, tries early if useful; early_majority = deliberate, waits for proof; late_majority = skeptical, price-sensitive, buys when it is the norm; laggard = resists change, buys only when necessary.
- If the request gives constraints, every persona must satisfy them.
- Company names are invented but typical for the country; never use a real company's name.
- Write every text field in {language_name}.

Return JSON only:
{{"personas": [{{"slot": <slot number>, "name": str, "age": int, "gender": str, "city": str, "occupation": "job title and role in buying", "company": str, "sector": str, "employees": int, "annual_revenue": str, "budget": "what the company spends on this kind of product or service today", "budget_authority": str, "current_solution": "current supplier, tool or manual way", "pain_points": str, "decision_process": "who is involved, how long it takes, what switching needs", "habits": "working day and tools used", "media": "where they hear about suppliers", "attitude_to_category": str}}]}}"""
SIZE_LABELS = {"0": "0 (owner only)", "10+": "10 or more"}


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


def _spread(values: list[str], n: int, seed: int) -> list[str]:
    """n values in near-equal shares, in a seeded random order."""
    out = [values[i % len(values)] for i in range(n)]
    random.Random(seed).shuffle(out)
    return out


def profile_hints(n: int, seed: int) -> list[dict[str, str]]:
    ages = _spread(AGE_BANDS, n, seed + 1)
    incomes = _spread(INCOME_BANDS, n, seed + 2)
    genders = _spread(GENDERS, n, seed + 3)
    return [
        {"age_band": a, "income_band": i, "gender_hint": g}
        for a, i, g in zip(ages, incomes, genders)
    ]


DRAWN = ("age", "gender", "city", "education", "urbanisation", "employment")


def _slot_profiles(study: Study) -> list[dict]:
    """Per-slot profile. Countries with official data (Turkey, and those in
    the Eurostat snapshot): exact age, gender, (Turkey) city, education,
    urbanisation and employment drawn in code; income follows
    from these. Elsewhere: the spread hints, with an explicit gender filter
    applied to every slot."""
    spec = grounding.resolve(study)
    if spec is None:
        hints = profile_hints(study.personas, study.seed)
        if study.gender != "any":
            gender_hint = "woman" if study.gender == "female" else "man"
            hints = [{**h, "gender_hint": gender_hint} for h in hints]
        return hints
    labels = GENDER_LABELS[study.language]
    people = grounding.draw(study.personas, spec, study.seed)
    return [{**{k: p[k] for k in DRAWN if k in p}, "gender": labels[p["gender"]]} for p in people]


def _business_slots(study: Study) -> list[dict]:
    """Per-slot company profile. Turkey: sector, size class, province and role
    drawn from enterprise counts. Elsewhere: size and role hints only."""
    if not demographics.is_turkey(study.country):
        return [{"employees": h["size"], "role": h["role"]} for h in business.hints(study.personas, study.seed)]
    names = business.sections()
    lang = 0 if study.language == "tr" else 1
    return [
        {"sector": names[f["sector"]][lang], "employees": SIZE_LABELS.get(f["size"], f["size"]), "city": f["city"], "role": f["role"]}
        for f in business.draw(study.personas, business.resolve(study), study.seed)
    ]


async def _mixed_panel(study: Study, chat, on_progress) -> list[dict]:
    """A "both" panel: individuals and businesses built separately, then
    joined with business ids following the individuals'."""
    sizes = business.split(study.personas, "both")
    done = [0, 0]

    def progress(k: int):
        def report(d: int, _t: int) -> None:
            done[k] = d
            if on_progress:
                on_progress(sum(done), study.personas)

        return report

    parts = await asyncio.gather(
        *[
            build_panel(dataclasses.replace(study, personas=n, customer_type=kind), chat, progress(k))
            for k, (kind, n) in enumerate(zip(("individuals", "businesses"), sizes))
            if n
        ]
    )
    if len(parts) == 2:
        for p in parts[1]:
            p["id"] += sizes[0]
    return [p for part in parts for p in part]


def _fits(persona: dict, slot: dict) -> bool:
    """A persona for a slot with a drawn age must have exactly that age."""
    if "age" not in slot:
        return True
    try:
        age = int(str(persona.get("age")).strip())
    except ValueError:
        return False
    if age != slot["age"]:
        return False
    persona["age"] = age
    return True


async def build_panel(
    study: Study,
    chat: Callable[..., Awaitable[str]] = None,
    on_progress: Optional[Callable[[int, int], None]] = None,
) -> list[dict]:
    """Personas for the study, in slot order. A slot the model fails to fill
    after ATTEMPTS tries is left out rather than sinking the whole study;
    raises only if no persona at all could be created, or on BudgetExceeded."""
    chat = chat or gpt.async_chat
    if study.customer_type == "both":
        return await _mixed_panel(study, chat, on_progress)
    is_business = study.customer_type == "businesses"
    segments = assign_segments(study.personas, study.seed)
    slots = _business_slots(study) if is_business else _slot_profiles(study)
    language_name = "Turkish" if study.language == "tr" else "English"
    system = (BUSINESS_SYSTEM if is_business else SYSTEM).format(language_name=language_name)
    batches = [
        list(range(i, min(i + BATCH_SIZE, len(segments))))
        for i in range(0, len(segments), BATCH_SIZE)
    ]
    constraints = {}  # explicit filters where exact values are not drawn
    if not is_business and grounding.country_code(study.country) is None and (
        study.age_min is not None or study.age_max is not None
    ):
        constraints["age_range"] = [study.age_min, study.age_max]
    if not demographics.is_turkey(study.country):
        if study.cities:
            constraints["cities"] = study.cities
        if is_business and study.sectors:
            constraints["sectors"] = [business.sections()[c][1] for c in study.sectors]
    done = 0
    errors: list[str] = []

    async def ask(slot_ids: list[int]) -> dict[int, dict]:
        request = {
            "target_audience": study.audience,
            "country": study.country,
            "currency": study.currency,
            "product_category": study.category or study.product_name,
            "slots": [{"slot": i, "adopter_segment": segments[i], **slots[i]} for i in slot_ids],
        }
        if constraints:
            request["constraints"] = constraints
        raw = await chat(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(request, ensure_ascii=False)},
            ],
            json_mode=True,
            purpose="persona",
        )
        found = {}
        for p in json.loads(raw).get("personas", []):
            if isinstance(p, dict) and p.get("slot") in slot_ids and p.get("name") and _fits(p, slots[p["slot"]]):
                found[p["slot"]] = p
        return found

    async def one_batch(slot_ids: list[int]) -> list[dict]:
        nonlocal done
        found: dict[int, dict] = {}
        for _ in range(ATTEMPTS):
            missing = [i for i in slot_ids if i not in found]
            if not missing:
                break
            try:
                found.update(await ask(missing))
            except BudgetExceeded:
                raise
            except Exception as e:  # bad JSON, provider error after retries, ...
                errors.append(str(e)[:200])
                log.warning("persona batch failed: %r", e)
        personas = []
        for i in slot_ids:
            if i in found:
                p = found[i]
                p["id"] = i
                p["segment"] = segments[i]
                p.update({k: slots[i][k] for k in DRAWN if k in slots[i]})
                if is_business:
                    p["customer_type"] = "business"
                    p.update({k: slots[i][k] for k in ("sector", "role") if k in slots[i]})
                    p["company_size"] = slots[i]["employees"]
                personas.append(p)
        done += len(slot_ids)
        if on_progress:
            on_progress(done, len(segments))
        return personas

    results = await asyncio.gather(*[one_batch(b) for b in batches])
    panel = [p for batch in results for p in batch]
    if not panel:
        raise RuntimeError("Could not create any personas" + (f": {errors[-1]}" if errors else ""))
    return panel
