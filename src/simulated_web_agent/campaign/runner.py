"""Run a campaign study end to end and write its files and report."""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional

from ..agent import anthropic_provider, gpt
from ..agent.usage import BudgetExceeded, ledger
from . import business
from .analysis import analyze
from .audience import build_panel
from .image import data_uri
from .interview import interview
from .pricing import cost_factors
from .report import render_report
from .study import Study

MAX_PARALLEL_CALLS = 8
IMAGE_TOKENS = 1600  # input tokens an attached image adds to each interview

SUMMARY_SYSTEM = """You are a senior market researcher. You get the aggregated results of a simulated customer panel (AI personas, not real people) for a product or campaign, plus samples of what the personas said.

Write a short, practical brief for a founder or marketer, in {language_name}:
- Base every claim on the numbers or quotes given. Do not invent data.
- Say plainly when the signal is weak, mixed or the panel is small.
- Recommendations must be concrete: which message, which channels, what to test next with real customers.
- Never recommend, estimate or judge a specific price or month, in any field: the panel is not reliable on either. If price comes up as a hesitation, report it as a hesitation and advise starting from competitors' prices and testing with real customers.
- The panel's favourite message is only a preference: it did not predict the winner in real headline tests. Present it as the one to try first against the others, not as the winner.
- If stats has "ideas", they are ranked by the panel's purchase likelihood: lead with that ranking. Treat ideas with close_to_first as level with the first, and do not read the percentages as sales forecasts.
- Refer to concepts and ideas by their text, never by their key (C1, I2...).
- If stats has "image", the panel rated an attached visual (ad, packaging, logo or poster) from 1 to 5: say how it landed and what to change in the message recommendation.
- stats.expected_buyers is the panel's mean chance of actually buying (0-1); the would_buy yes/maybe/no split is drawn from those chances. Lead with expected_buyers when talking about demand.
- Remember the known bias of simulated panels: they are usually more positive and less varied than real customers, so treat purchase intent as an upper bound.

Return JSON only:
{{"headline": str, "findings": [str], "recommendations": {{"message": str, "channels": str}}, "next_steps": [str], "cautions": [str]}}"""


def estimate_cost(
    study: Study, provider: str = "anthropic", with_image: bool = False
) -> dict[str, float]:
    """Rough USD range before running, from token counts per persona (panel
    and interview on the small model, Haiku 5.5 by default) plus one summary
    on the large model (Sonnet 5.5), scaled for the provider's prices.
    ``with_image`` counts an image that is chosen but not uploaded yet."""
    small, large = cost_factors(provider)
    per_persona = 0.0006 + 0.0001 * len(study.custom_questions)
    if study.ask_price and study.candidate_prices:
        per_persona += 0.0003  # separate price-intent question
    if study.ask_ideas:
        per_persona += 0.0003  # ideas are compared in their own question
    if study.image or with_image:
        per_persona += IMAGE_TOKENS * anthropic_provider.PRICES["claude-haiku-5-5"][0] / 1e6
    expected = study.personas * per_persona * small + 0.05 * large
    return {"low": round(expected * 0.5, 3), "expected": round(expected, 3), "high": round(expected * 2, 3)}


class RunStopped(RuntimeError):
    """Raised instead of making a call once the run has been stopped."""


def stop_kind(e: Exception) -> Optional[str]:
    """Why an error ends the whole run, or None if it only costs one answer.

    "limit": the user's spending limit. "provider": the API refuses every
    call, e.g. the credit ran out or the key is invalid.
    """
    if isinstance(e, BudgetExceeded):
        return "limit"
    if isinstance(e, anthropic_provider.MissingApiKey) or getattr(e, "status_code", None) in (401, 402, 403, 404):
        return "provider"
    text = str(e).lower()
    # Anthropic reports an empty balance as a 400, OpenAI as a 429.
    if any(s in text for s in ("credit balance", "insufficient_quota", "exceeded your current quota")):
        return "provider"
    return None


def _limited(chat: Callable[..., Awaitable[str]], limit: int, stopped: list):
    """At most ``limit`` calls at a time, and none once ``stopped`` is filled."""
    sem = asyncio.Semaphore(limit)

    async def call(*args, **kwargs):
        async with sem:
            if stopped:
                raise RunStopped(stopped[0][1])
            return await chat(*args, **kwargs)

    return call


def _samples(study: Study, personas: list[dict], answers: list[dict], k: int = 40) -> dict:
    rows = []
    for p, a in list(zip(personas, answers))[:k]:
        row = {
            "segment": p.get("segment"),
            "age": p.get("age"),
            "occupation": p.get("occupation"),
            "purchase_likelihood": a.get("purchase_likelihood"),
            "would_buy": a.get("would_buy"),
            "quote": a.get("quote"),
            "hesitation": a.get("hesitation"),
            "convince": a.get("convince"),
        }
        if a.get("concepts"):
            row["concept_why"] = a["concepts"].get("why")
        if a.get("custom"):
            row["custom"] = a["custom"]
        if a.get("image_reaction"):
            row["image_comment"] = a["image_reaction"].get("comment")
        rows.append(row)
    return {"answers": rows, "custom_questions": study.custom_questions}


def _compact_stats(stats: dict) -> dict:
    """Stats for the summary prompt, without the price answers and months: the
    summary must not turn those into advice."""
    return {k: v for k, v in stats.items() if k not in ("price", "timing")}


async def summarize(study: Study, stats: dict, personas, answers, chat) -> dict:
    language_name = "Turkish" if study.language == "tr" else "English"
    payload = {
        "product": {"name": study.product_name, "description": study.product_description},
        "audience": study.audience,
        "country": study.country,
        "currency": study.currency,
        "concepts": {f"C{i + 1}": c for i, c in enumerate(study.concepts)},
        "stats": _compact_stats(stats),
        "samples": _samples(study, personas, answers),
    }
    raw = await chat(
        [
            {"role": "system", "content": SUMMARY_SYSTEM.format(language_name=language_name)},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False, default=str)},
        ],
        json_mode=True,
        model="large",
        purpose="campaign_summary",
    )
    return json.loads(raw)


async def run_study(
    study: Study,
    out_dir: Optional[Path] = None,
    chat: Optional[Callable[..., Awaitable[str]]] = None,
    on_progress: Optional[Callable[[dict], None]] = None,
    image: Optional[bytes] = None,
) -> dict[str, Any]:
    """Build the panel, interview everyone, analyse, summarise, write the report.

    ``image`` holds the bytes of the upload named by ``study.image``; the
    caller resolves the id. Returns a dict with the output folder, stats,
    summary and cost. If the spending limit is reached or the provider starts
    refusing calls midway, the report is still written from the answers
    collected so far and marked as partial (``partial_kind``: "limit" or
    "provider"). A provider refusal before any answer is raised instead.
    """
    if bool(study.image) != (image is not None):
        raise ValueError("study.image and the image bytes must be given together")
    image_uri = data_uri(image) if image is not None else None
    stopped: list[tuple[str, str]] = []  # (kind, message) of what ended the run
    chat = _limited(chat or gpt.async_chat, MAX_PARALLEL_CALLS, stopped)
    ping = on_progress or (lambda e: None)
    run_id = f"{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}_{uuid.uuid4().hex[:4]}"
    out_dir = Path(out_dir or Path("runs") / f"campaign_{run_id}")
    out_dir.mkdir(parents=True, exist_ok=True)
    session = ledger.start_session()
    (out_dir / "study.json").write_text(json.dumps(study.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    panel_spec = business.panel_spec(study)
    if panel_spec:
        (out_dir / "panel.json").write_text(json.dumps(panel_spec, ensure_ascii=False, indent=2), encoding="utf-8")

    personas: list[dict] = []
    answers: list[dict] = []
    summary: dict = {}
    try:
        ping({"phase": "personas", "done": 0, "total": study.personas})
        personas = await build_panel(
            study, chat, lambda d, t: ping({"phase": "personas", "done": d, "total": t})
        )
        (out_dir / "personas.json").write_text(json.dumps(personas, ensure_ascii=False, indent=2), encoding="utf-8")

        done = 0

        async def ask(p):
            nonlocal done
            try:
                a = await interview(study, p, chat, image_uri)
            except RunStopped:
                return None
            except Exception as e:
                if kind := stop_kind(e):
                    # Keep the answers already collected; the others return None.
                    stopped.append((kind, str(e)))
                    return None
                a = {"error": str(e)[:200]}  # one bad answer should not sink the study
            done += 1
            ping({"phase": "interviews", "done": done, "total": len(personas)})
            return a

        answers = await asyncio.gather(*[ask(p) for p in personas])
    except BudgetExceeded as e:
        stopped.append(("limit", str(e)))

    pairs = [(p, a) for p, a in zip(personas, answers) if a and "error" not in a]
    personas_ok = [p for p, _ in pairs]
    answers_ok = [a for _, a in pairs]
    if not answers_ok and stopped and stopped[0][0] == "provider":
        raise RuntimeError(stopped[0][1])  # nothing to report on
    (out_dir / "answers.json").write_text(
        json.dumps([{"persona_id": p["id"], **a} for p, a in pairs], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    stats = analyze(study, personas_ok, answers_ok)
    (out_dir / "analysis.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    if answers_ok and not stopped:
        ping({"phase": "summary", "done": 0, "total": 1})
        try:
            summary = await summarize(study, stats, personas_ok, answers_ok, chat)
        except Exception as e:
            if kind := stop_kind(e):
                stopped.append((kind, str(e)))
            else:
                summary = {"error": str(e)[:300]}
        (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    partial_kind, partial = stopped[0] if stopped else (None, None)
    usage = session.to_dict()
    session.write(out_dir / "usage.json")
    html = render_report(
        study, stats, summary, personas_ok, answers_ok, usage, partial_kind,
        image_uri=image_uri, panel_spec=panel_spec,
    )
    (out_dir / "report.html").write_text(html, encoding="utf-8")
    ping({"phase": "done", "done": 1, "total": 1})
    return {
        "out_dir": str(out_dir),
        "report": str(out_dir / "report.html"),
        "stats": stats,
        "summary": summary,
        "usage": usage,
        "partial": partial,
        "partial_kind": partial_kind,
        "answered": len(answers_ok),
        "requested": study.personas,
    }
