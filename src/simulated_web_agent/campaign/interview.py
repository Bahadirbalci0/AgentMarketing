"""Ask each persona the study's questions and validate the answers.

Everything is asked in one call, with the study's image attached if it has
one, except purchase intent at the candidate prices: that comes in a second
call, so the open price questions (Van Westendorp) are answered without
seeing, and anchoring on, the prices the founder has in mind.
"""

from __future__ import annotations

import json
import random
from typing import Any, Awaitable, Callable, Optional

from .study import CHANNELS, Study

SYSTEM = """You are role-playing one real person answering a market research questionnaire.
Answer only as this person would, from their income, habits, household and attitude, in first person.

Be honest, not polite:
- If this person would not buy, say so. Most people do not buy most new products.
- Prices: think about this person's actual budget and what they pay today for alternatives.
- Do not praise the product unless this person really would.
- Keep scale meanings exact: being interested or willing to consider is not the same as buying.
- Where the profile says nothing, answer as people like this would on average, not as a stereotype, and do not invent personal history to justify an answer.
- Anything about the product that the description does not say is unknown to you: do not assume it; say what you would need to know.
- Do not force variety or extreme answers; a middle or unsure answer is fine when it is true.
- Keep text answers short and concrete (one or two sentences).
- Write all text in {language_name}.

Return JSON only, with exactly these fields:
{schema}"""


def answer_schema(study: Study, concept_keys: list[str]) -> dict[str, Any]:
    schema: dict[str, Any] = {
        "interest": "1-5, how interested you are in this product",
        "would_buy": "yes | maybe | no",
    }
    if study.ask_price:
        price: dict[str, Any] = {
            "too_cheap": f"price in {study.currency} at which it is so cheap you would doubt its quality",
            "cheap": f"price in {study.currency} at which it is a bargain",
            "expensive": f"price in {study.currency} at which it starts to feel expensive but you would still consider it",
            "too_expensive": f"price in {study.currency} at which it is too expensive to consider",
        }
        schema["price"] = price
    if study.ask_timing:
        schema["timing"] = {
            "best_month": "1-12, the month you would most likely buy or respond to a campaign for this",
            "why": "short reason",
        }
    if study.ask_concepts:
        schema["concepts"] = {
            "ratings": {k: "1-5 appeal" for k in concept_keys},
            "preferred": "the key of the one you prefer",
            "why": "short reason",
        }
    if study.ask_channels:
        schema["channels"] = (
            "up to 3 of: " + ", ".join(CHANNELS) + " (where you would most likely notice or buy this)"
        )
    if study.image:
        schema["image_reaction"] = {
            "appeal": "1-5, how much the attached image appeals to you",
            "comment": "short reason: what catches your eye or puts you off",
        }
    schema["hesitation"] = "your biggest reason not to buy"
    schema["convince"] = "what would make you buy"
    if study.custom_questions:
        schema["custom"] = {f"q{i + 1}": q for i, q in enumerate(study.custom_questions)}
    schema["quote"] = "one sentence: your honest first reaction"
    return schema


def intent_schema(study: Study) -> dict[str, Any]:
    return {
        "intent_at": {
            _price_key(p): f"1-5, how likely you would buy at {_price_key(p)} {study.currency}"
            for p in study.candidate_prices
        }
    }


def _price_key(p: float) -> str:
    return str(int(p)) if float(p).is_integer() else str(p)


def concept_order(study: Study, persona_id: int) -> list[tuple[str, str]]:
    """Concepts keyed C1..Cn in the study's order, shown in a per-persona random
    order so that position does not favour the first option."""
    keyed = [(f"C{i + 1}", c) for i, c in enumerate(study.concepts)]
    random.Random(study.seed * 1000 + persona_id).shuffle(keyed)
    return keyed


async def interview(
    study: Study,
    persona: dict,
    chat: Callable[..., Awaitable[str]],
    image_uri: Optional[str] = None,
) -> dict:
    """``image_uri`` is the study's image as a data URI; it is required when
    the study has one and shown only with the main questions."""
    if study.image and not image_uri:
        raise ValueError("the study has an image but none was given")
    keyed = concept_order(study, persona["id"]) if study.ask_concepts else []
    schema = answer_schema(study, [k for k, _ in sorted(keyed)])
    language_name = "Turkish" if study.language == "tr" else "English"

    async def ask(schema: dict, briefing: dict, image: Optional[str] = None) -> dict:
        text = json.dumps(briefing, ensure_ascii=False)
        content: Any = text
        if image:
            content = [
                {"type": "image_url", "image_url": {"url": image}},
                {"type": "text", "text": text},
            ]
        raw = await chat(
            [
                {
                    "role": "system",
                    "content": SYSTEM.format(
                        language_name=language_name,
                        schema=json.dumps(schema, indent=1, ensure_ascii=False),
                    ),
                },
                {"role": "user", "content": content},
            ],
            json_mode=True,
            purpose="campaign_answer",
        )
        return json.loads(raw)

    briefing: dict[str, Any] = {
        "you_are": {k: v for k, v in persona.items() if k not in ("id",)},
        "product": {
            "name": study.product_name,
            "description": study.product_description,
            "category": study.category,
        },
        "country": study.country,
        "currency": study.currency,
    }
    base_briefing = dict(briefing)
    if keyed:
        briefing["concepts_to_rate"] = [{"key": k, "text": t} for k, t in keyed]
    if study.image:
        briefing["attached_image"] = "the product's ad, packaging, logo or poster"
    answer = await ask(schema, briefing, image_uri if study.image else None)
    if study.ask_price and study.candidate_prices:
        intents = await ask(intent_schema(study), base_briefing)
        found = intents.get("intent_at") or (intents.get("price") or {}).get("intent_at")
        if not isinstance(answer.get("price"), dict):
            answer["price"] = {}
        answer["price"]["intent_at"] = found or {}
    return clean_answer(answer, study)


def _num(v: Any, lo: float | None = None, hi: float | None = None) -> float | None:
    try:
        x = float(str(v).replace(",", ".").strip())
    except (TypeError, ValueError):
        return None
    if lo is not None and x < lo or hi is not None and x > hi:
        return None
    return x


def clean_answer(a: dict, study: Study) -> dict:
    """Coerce a model answer into the expected types; drop what does not fit."""
    out: dict[str, Any] = {
        "interest": _num(a.get("interest"), 1, 5),
        "would_buy": str(a.get("would_buy", "")).strip().lower()
        if str(a.get("would_buy", "")).strip().lower() in ("yes", "maybe", "no")
        else None,
        "hesitation": str(a.get("hesitation", "") or "")[:400],
        "convince": str(a.get("convince", "") or "")[:400],
        "quote": str(a.get("quote", "") or "")[:400],
    }
    if study.ask_price:
        p = a.get("price") or {}
        vw = {k: _num(p.get(k), 0) for k in ("too_cheap", "cheap", "expensive", "too_expensive")}
        # Van Westendorp answers must be ordered; otherwise drop them.
        vals = [vw[k] for k in ("too_cheap", "cheap", "expensive", "too_expensive")]
        out["price"] = vw if all(v is not None for v in vals) and vals == sorted(vals) else None
        intents = p.get("intent_at") or {}
        out["intent_at"] = {
            _price_key(price): _num(intents.get(_price_key(price)), 1, 5)
            for price in study.candidate_prices
        }
    if study.ask_timing:
        t = a.get("timing") or {}
        month = _num(t.get("best_month"), 1, 12)
        out["timing"] = {
            "best_month": int(month) if month else None,
            "why": str(t.get("why", "") or "")[:300],
        }
    if study.ask_concepts:
        c = a.get("concepts") or {}
        keys = [f"C{i + 1}" for i in range(len(study.concepts))]
        ratings = c.get("ratings") or {}
        pref = str(c.get("preferred", "")).strip()
        out["concepts"] = {
            "ratings": {k: _num(ratings.get(k), 1, 5) for k in keys},
            "preferred": pref if pref in keys else None,
            "why": str(c.get("why", "") or "")[:300],
        }
    if study.ask_channels:
        ch = a.get("channels") or []
        if isinstance(ch, str):
            ch = [x.strip() for x in ch.split(",")]
        out["channels"] = [x for x in ch if x in CHANNELS][:3]
    if study.image:
        r = a.get("image_reaction") or {}
        if not isinstance(r, dict):
            r = {}
        out["image_reaction"] = {
            "appeal": _num(r.get("appeal"), 1, 5),
            "comment": str(r.get("comment", "") or "")[:300],
        }
    if study.custom_questions:
        cu = a.get("custom") or {}
        out["custom"] = {
            f"q{i + 1}": str(cu.get(f"q{i + 1}", "") or "")[:400]
            for i in range(len(study.custom_questions))
        }
    return out
