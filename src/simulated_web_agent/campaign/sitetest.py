"""Site / landing page test: personas use the page in a real browser, then
each one is debriefed, and the sessions become one report.

Only run this against pages you own or have permission to test.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime
from html import escape
from pathlib import Path
from statistics import mean
from typing import Any, Awaitable, Callable, Optional

from ..agent import gpt
from ..agent.usage import BudgetExceeded, ledger
from .audience import build_panel
from .pricing import cost_factors
from .report import CSS, _unique, print_button
from .study import Study, validate_panel_filters

log = logging.getLogger(__name__)


@dataclass
class SiteTest:
    url: str
    task: str
    audience: str
    language: str = "tr"
    personas: int = 3
    max_steps: int = 15
    country: str = "Türkiye"
    currency: str = "TRY"
    seed: int = 7
    age_min: Optional[int] = None
    age_max: Optional[int] = None
    gender: str = "any"
    cities: list[str] = field(default_factory=list)
    customer_type: str = "individuals"  # individuals | businesses | both
    sectors: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SiteTest":
        t = cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
        if not t.url.startswith(("http://", "https://")):
            raise ValueError("url must start with http:// or https://")
        if not t.task.strip() or not t.audience.strip():
            raise ValueError("task and audience are required")
        if t.language not in ("tr", "en"):
            raise ValueError("language must be 'tr' or 'en'")
        t.personas = max(1, min(int(t.personas), 10))
        t.max_steps = max(3, min(int(t.max_steps), 40))
        validate_panel_filters(t)
        return t


def estimate_cost(test: SiteTest, provider: str = "anthropic") -> dict[str, float]:
    """Per step: page reading and acting on the small model (Haiku 5.5 by
    default, ~0.8 cents), planning on the large model (Sonnet 5.5, ~2.7
    cents); plus panel, debriefs and summary. Scaled for the provider."""
    small, large = cost_factors(provider)
    per_step = 0.008 * small + 0.027 * large
    expected = test.personas * (test.max_steps * per_step + 0.002 * small) + 0.05 * large
    return {"low": round(expected * 0.4, 2), "expected": round(expected, 2), "high": round(expected * 2, 2)}


def persona_text(p: dict) -> str:
    fields = [
        ("Name", "name"), ("Age", "age"), ("Gender", "gender"), ("City", "city"),
        ("Occupation", "occupation"), ("Monthly income", "monthly_income"),
        ("Household", "household"), ("Habits", "habits"), ("Media", "media"),
        ("Spending style", "spending_style"), ("Company", "company"), ("Sector", "sector"),
        ("Company size", "company_size"), ("Employees", "employees"), ("Annual revenue", "annual_revenue"),
        ("Budget", "budget"), ("Budget authority", "budget_authority"), ("Current solution", "current_solution"),
        ("Pain points", "pain_points"), ("Decision process", "decision_process"), ("Attitude", "attitude_to_category"),
        ("Adopter segment", "segment"),
    ]  # fmt: skip
    return "\n".join(f"{label}: {p[k]}" for label, k in fields if p.get(k) not in (None, ""))


DEBRIEF_SYSTEM = """You are the person described, right after trying to do a task on a website.
Below is your memory of the session. Answer honestly in first person, in {language_name}, as this person.
Return JSON only:
{{"completed": "yes | partly | no", "ease": "1-5 (5 = very easy)", "confusing": [str], "liked": [str], "would_continue": "yes | maybe | no", "quote": "one sentence about the experience"}}"""

SUMMARY_SYSTEM = """You are a UX researcher. Below are debriefs and stats from simulated users (AI personas, not real people) who tried a task on a web page.
Write in {language_name}. Base claims only on what is given, name concrete problems and fixes, and say when evidence is thin.
Return JSON only: {{"headline": str, "problems": [str], "fixes": [str], "positives": [str]}}"""


async def debrief(test: SiteTest, persona: dict, memory: str, chat) -> dict:
    language_name = "Turkish" if test.language == "tr" else "English"
    raw = await chat(
        [
            {"role": "system", "content": DEBRIEF_SYSTEM.format(language_name=language_name)},
            {
                "role": "user",
                "content": json.dumps(
                    {"you_are": persona_text(persona), "task": test.task, "memory": memory[-12000:]},
                    ensure_ascii=False,
                ),
            },
        ],
        json_mode=True,
        purpose="survey",
    )
    d = json.loads(raw)
    try:
        ease = float(d.get("ease"))
        ease = ease if 1 <= ease <= 5 else None
    except (TypeError, ValueError):
        ease = None
    return {
        "completed": d.get("completed") if d.get("completed") in ("yes", "partly", "no") else None,
        "ease": ease,
        "confusing": [str(x)[:300] for x in (d.get("confusing") or [])][:5],
        "liked": [str(x)[:300] for x in (d.get("liked") or [])][:5],
        "would_continue": d.get("would_continue") if d.get("would_continue") in ("yes", "maybe", "no") else None,
        "quote": str(d.get("quote") or "")[:300],
    }


def read_session(trace_dir: Path) -> dict:
    trace_dir = Path(trace_dir)
    actions = []
    if (trace_dir / "action_trace.json").exists():
        actions = json.loads((trace_dir / "action_trace.json").read_text(encoding="utf-8"))
    memory_file = trace_dir / f"{trace_dir.name}.txt"
    memory = memory_file.read_text(encoding="utf-8") if memory_file.exists() else ""
    usage = {}
    if (trace_dir / "usage.json").exists():
        usage = json.loads((trace_dir / "usage.json").read_text(encoding="utf-8"))
    return {"steps": len(actions), "memory": memory, "usage": usage, "error": (trace_dir / "error.txt").exists()}


async def run_site_test(
    test: SiteTest,
    out_dir: Optional[Path] = None,
    chat: Optional[Callable[..., Awaitable[str]]] = None,
    run_sessions: Optional[Callable[..., Awaitable[list]]] = None,
    on_progress: Optional[Callable[[dict], None]] = None,
) -> dict[str, Any]:
    chat = chat or gpt.async_chat
    ping = on_progress or (lambda e: None)
    out_dir = Path(out_dir or Path("runs") / f"site_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "test.json").write_text(json.dumps(asdict(test), ensure_ascii=False, indent=2), encoding="utf-8")
    session_usage = ledger.start_session()
    partial = None

    panel_study = Study(
        product_name=test.url, product_description=test.task, audience=test.audience,
        language=test.language, country=test.country, currency=test.currency,
        personas=test.personas, seed=test.seed, age_min=test.age_min, age_max=test.age_max,
        gender=test.gender, cities=test.cities, customer_type=test.customer_type, sectors=test.sectors,
    )  # fmt: skip
    ping({"phase": "personas", "done": 0, "total": test.personas})
    personas = await build_panel(panel_study, chat)
    (out_dir / "personas.json").write_text(json.dumps(personas, ensure_ascii=False, indent=2), encoding="utf-8")

    if run_sessions is None:
        from ..main.experiment import experiment_async

        async def run_sessions(agents, start_url, max_steps, on_progress):
            return await experiment_async(
                agents=agents, start_url=start_url, max_steps=max_steps,
                concurrency=min(3, len(agents)), on_progress=on_progress,
                apply_llm_config=False,
            )  # fmt: skip

    ping({"phase": "sessions", "done": 0, "total": len(personas)})
    agents = [{"persona": persona_text(p), "intent": test.task} for p in personas]
    trace_dirs = await run_sessions(
        agents, test.url, test.max_steps,
        lambda d, t: ping({"phase": "sessions", "done": d, "total": t}),
    )  # fmt: skip

    sessions = []
    for p, td in zip(personas, trace_dirs):
        s = read_session(td) if isinstance(td, (str, Path)) else {"steps": 0, "memory": "", "usage": {}, "error": True}
        s["persona"] = p
        sessions.append(s)

    ping({"phase": "debrief", "done": 0, "total": len(sessions)})
    for i, s in enumerate(sessions):
        if not s["memory"]:
            s["debrief"] = None
            continue
        try:
            s["debrief"] = await debrief(test, s["persona"], s["memory"], chat)
        except BudgetExceeded as e:
            partial = str(e)
            break
        except Exception as e:
            log.warning("debrief failed: %r", e)
            s["debrief"] = None
        ping({"phase": "debrief", "done": i + 1, "total": len(sessions)})

    debriefs = [s.get("debrief") for s in sessions if s.get("debrief")]
    stats = {
        "sessions": len(sessions),
        "completed": {k: sum(d["completed"] == k for d in debriefs) for k in ("yes", "partly", "no")},
        "ease_mean": mean([d["ease"] for d in debriefs if d["ease"]]) if any(d["ease"] for d in debriefs) else None,
        "steps_mean": mean([s["steps"] for s in sessions]) if sessions else None,
        "errors": sum(s["error"] for s in sessions),
    }

    summary: dict = {}
    if debriefs and partial is None:
        language_name = "Turkish" if test.language == "tr" else "English"
        try:
            raw = await chat(
                [
                    {"role": "system", "content": SUMMARY_SYSTEM.format(language_name=language_name)},
                    {"role": "user", "content": json.dumps({"task": test.task, "url": test.url, "stats": stats, "debriefs": debriefs}, ensure_ascii=False)},
                ],
                json_mode=True,
                model="large",
                purpose="campaign_summary",
            )
            summary = json.loads(raw)
        except BudgetExceeded as e:
            partial = str(e)
        except Exception as e:
            summary = {"error": str(e)[:300]}

    # Each browsing session runs in its own task and keeps its own ledger
    # (usage.json in its folder); add them to panel, debrief and summary.
    usage = session_usage.to_dict()
    for s in sessions:
        st = (s.get("usage") or {}).get("total") or {}
        for key in ("calls", "input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens", "cost_usd"):
            usage["total"][key] = usage["total"].get(key, 0) + st.get(key, 0)
        usage["by_purpose"].setdefault("browsing_sessions", {"cost_usd": 0.0, "calls": 0})
        usage["by_purpose"]["browsing_sessions"]["cost_usd"] += st.get("cost_usd", 0)
        usage["by_purpose"]["browsing_sessions"]["calls"] += st.get("calls", 0)
    (out_dir / "usage.json").write_text(json.dumps(usage, indent=2), encoding="utf-8")
    result = {"stats": stats, "summary": summary, "sessions": [{k: v for k, v in s.items() if k != "memory"} for s in sessions]}
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    html = render_site_report(test, stats, summary, sessions, usage, partial)
    (out_dir / "report.html").write_text(html, encoding="utf-8")
    ping({"phase": "done", "done": 1, "total": 1})
    return {"out_dir": str(out_dir), "report": str(out_dir / "report.html"), "stats": stats, "summary": summary, "usage": usage, "partial": partial}


L = {
    "tr": {
        "title": "Site Testi Raporu", "task": "Görev", "sessions": "oturum", "completed": "Görevi tamamladı",
        "yes": "Evet", "partly": "Kısmen", "no": "Hayır", "ease": "Kolaylık (1-5)", "steps": "Ortalama adım",
        "summary": "Özet", "problems": "Sorunlar", "fixes": "Öneriler", "positives": "İyi olanlar",
        "per_persona": "Persona bazında", "persona": "Persona", "confusing": "Kafa karıştıran", "cost": "Bu raporun maliyeti",
        "session_error": "Tarayıcı oturumu hata nedeniyle sona erdi.",
        "partial": "Harcama limitine ulaşıldı; rapor toplanan verilerden üretildi.",
        "disclaimer": "Bu oturumlar yapay zekâ personalarının gerçek bir tarayıcıda yaptığı denemelerdir, gerçek kullanıcılar değildir. Sorunları erken ve ucuza bulmak için kullan, önemli kararları gerçek kullanıcılarla doğrula.",
    },
    "en": {
        "title": "Site Test Report", "task": "Task", "sessions": "sessions", "completed": "Completed the task",
        "yes": "Yes", "partly": "Partly", "no": "No", "ease": "Ease (1-5)", "steps": "Average steps",
        "summary": "Summary", "problems": "Problems", "fixes": "Fixes", "positives": "What worked",
        "per_persona": "Per persona", "persona": "Persona", "confusing": "Confusing", "cost": "Cost of this report",
        "session_error": "The browser session ended with an error.",
        "partial": "The spending limit was reached; the report uses the data collected so far.",
        "disclaimer": "These sessions were run by AI personas in a real browser, not by real users. Use them to find problems early and cheaply, and confirm important decisions with real users.",
    },
}  # fmt: skip


def render_site_report(test: SiteTest, stats, summary, sessions, usage, partial) -> str:
    t = L[test.language]
    pct = (lambda x: f"%{round(x * 100)}") if test.language == "tr" else (lambda x: f"{round(x * 100)}%")
    n = max(stats["sessions"], 1)
    h = [f"<!DOCTYPE html><html lang='{test.language}'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"]
    h.append(f"<title>{escape(t['title'])}</title><style>{CSS}</style></head><body><main>")
    h.append(print_button(test.language))
    h.append(f"<h1>{escape(t['title'])}</h1><div class='muted'>{escape(test.url)} · {stats['sessions']} {t['sessions']}</div>")
    h.append(f"<p><b>{escape(t['task'])}:</b> {escape(test.task)}</p><p class='note'>{escape(t['disclaimer'])}</p>")
    if partial:
        h.append(f"<p class='note warn'>{escape(t['partial'])}</p>")
    if stats["errors"]:
        h.append(f"<p class='note warn'>{escape(t['session_error'])} ({stats['errors']}/{stats['sessions']})</p>")
    h.append("<div class='kpis'>")
    for k in ("yes", "partly", "no"):
        h.append(f"<div class='kpi'>{escape(t['completed'])}: {escape(t[k])}<b>{pct(stats['completed'][k] / n)}</b></div>")
    if stats.get("ease_mean"):
        h.append(f"<div class='kpi'>{escape(t['ease'])}<b>{stats['ease_mean']:.1f}</b></div>")
    if stats.get("steps_mean") is not None:
        h.append(f"<div class='kpi'>{escape(t['steps'])}<b>{stats['steps_mean']:.1f}</b></div>")
    h.append("</div>")
    if summary and "error" not in summary:
        h.append(f"<section class='card'><h2>{escape(t['summary'])}</h2>")
        if summary.get("headline"):
            h.append(f"<p><b>{escape(str(summary['headline']))}</b></p>")
        for key in ("problems", "fixes", "positives"):
            if summary.get(key):
                h.append(f"<h3>{escape(t[key])}</h3><ul>" + "".join(f"<li>{escape(str(x))}</li>" for x in summary[key]) + "</ul>")
        h.append("</section>")
    confusing = _unique([c for s in sessions if s.get("debrief") for c in s["debrief"]["confusing"]])
    if confusing:
        items = "".join(f"<li>{escape(c)}</li>" for c in confusing[:12])
        h.append(f"<section class='card'><h2>{escape(t['confusing'])}</h2><ul>{items}</ul></section>")
    h.append(f"<section class='card'><h2>{escape(t['per_persona'])}</h2><table><tr><th>{escape(t['persona'])}</th><th>{escape(t['completed'])}</th><th class='num'>{escape(t['ease'])}</th><th class='num'>{escape(t['steps'])}</th></tr>")
    for s in sessions:
        p, d = s["persona"], s.get("debrief") or {}
        who = ", ".join(str(x) for x in (p.get("name"), p.get("age"), p.get("occupation")) if x)
        quote = f"<div class='muted'>“{escape(d['quote'])}”</div>" if d.get("quote") else ""
        outcome = t["session_error"] if s["error"] else t.get(d.get("completed") or "", "–")
        h.append(f"<tr><td>{escape(who)}{quote}</td><td>{escape(outcome)}</td><td class='num'>{d.get('ease') or '–'}</td><td class='num'>{s['steps']}</td></tr>")
    h.append("</table></section>")
    tot = usage.get("total", {})
    h.append(f"<p class='muted'>{escape(t['cost'])}: ${tot.get('cost_usd', 0):.4f} · {tot.get('calls', 0)}</p></main></body></html>")
    return "".join(h)
