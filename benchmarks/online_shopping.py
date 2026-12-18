"""Benchmark: does the panel reproduce an official survey result?

Builds panels exactly as a campaign study does, asks every persona the
Eurostat ICT survey question "In the last 12 months, have you bought or
ordered goods or services over the internet for private use?" and compares
the share of yes answers with the official figures (Eurostat isoc_ec_ib20,
indicator I_BLT12, individuals aged 16-74, 2026).

Run from the repo root (uses ANTHROPIC_API_KEY from .env; costs about $1):
    python benchmarks/online_shopping.py --out runs/benchmark_online_shopping
"""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from dotenv import load_dotenv

# Eurostat isoc_ec_ib20, I_BLT12, % of individuals aged 16-74, reference year 2026.
OFFICIAL = {
    "TR": {"total": 56.03, "male": 57.96, "female": 54.11,
           "16-24": 79.03, "25-34": 83.20, "35-44": 66.90, "45-54": 44.85, "55-64": 22.65, "65-74": 9.63},
    "DE": {"total": 81.45, "male": 81.43, "female": 81.47,
           "16-24": 82.23, "25-34": 90.75, "35-44": 89.44, "45-54": 85.88, "55-64": 77.86, "65-74": 62.78},
    "FR": {"total": 79.61, "male": 78.96, "female": 80.22,
           "16-24": 86.04, "25-34": 93.14, "35-44": 90.23, "45-54": 83.47, "55-64": 68.69, "65-74": 56.28},
    "IT": {"total": 59.60, "male": 60.59, "female": 58.62,
           "16-24": 72.33, "25-34": 77.42, "35-44": 73.99, "45-54": 63.59, "55-64": 48.28, "65-74": 30.80},
}
COUNTRIES = {
    "TR": dict(country="Türkiye", currency="TRY", language="tr",
               audience="Türkiye'de yaşayan 16-74 yaş arası herkes: genel nüfus"),
    "DE": dict(country="Germany", currency="EUR", language="en",
               audience="Everyone aged 16-74 living in Germany: the general population"),
    "FR": dict(country="France", currency="EUR", language="en",
               audience="Everyone aged 16-74 living in France: the general population"),
    "IT": dict(country="Italy", currency="EUR", language="en",
               audience="Everyone aged 16-74 living in Italy: the general population"),
}
AGE_GROUPS = [(16, 24), (25, 34), (35, 44), (45, 54), (55, 64), (65, 74)]

QUESTION_SYSTEM = """You are role-playing one real person answering an official household survey.
Answer only as this person would, from their age, income, habits, household and attitude, in first person.
Be honest: answer what this person actually did, not what would be convenient or expected.
Write all text in {language_name}.

Return JSON only: {{"answer": "yes | no", "why": "one short sentence"}}"""

QUESTION = {
    "tr": "Son 12 ayda internet üzerinden kişisel kullanımınız için mal veya hizmet satın aldınız ya da sipariş verdiniz mi?",
    "en": "In the last 12 months, have you bought or ordered goods or services over the internet for private use?",
}


def age_group(age) -> str | None:
    try:
        a = int(age)
    except (TypeError, ValueError):
        return None
    return next((f"{lo}-{hi}" for lo, hi in AGE_GROUPS if lo <= a <= hi), None)


def sex(persona: dict) -> str | None:
    g = str(persona.get("gender", "")).strip().lower()
    if g.startswith(("k", "w", "f")):  # Kadın, woman, female
        return "female"
    if g.startswith(("e", "m")):  # Erkek, man, male
        return "male"
    return None


async def run_country(code: str, n: int, seed: int) -> list[dict]:
    from simulated_web_agent.agent import gpt
    from simulated_web_agent.campaign.audience import build_panel
    from simulated_web_agent.campaign.study import Study

    cfg = COUNTRIES[code]
    study = Study(
        product_name="Online shopping" if cfg["language"] == "en" else "İnternetten alışveriş",
        product_description=("Buying or ordering goods or services over the internet for private use."
                             if cfg["language"] == "en" else
                             "İnternet üzerinden kişisel kullanım için mal veya hizmet satın almak ya da sipariş vermek."),
        category="e-commerce",
        personas=n,
        age_min=16,
        age_max=74,
        seed=seed,
        **cfg,
    )
    study.validate()
    personas = await build_panel(study, gpt.async_chat)
    system = QUESTION_SYSTEM.format(language_name="Turkish" if cfg["language"] == "tr" else "English")
    sem = asyncio.Semaphore(8)

    async def ask(p: dict) -> dict:
        profile = {k: v for k, v in p.items() if k not in ("id", "slot", "segment")}
        async with sem:
            try:
                raw = await gpt.async_chat(
                    [
                        {"role": "system", "content": system},
                        {"role": "user", "content": json.dumps(
                            {"you_are": profile, "country": cfg["country"], "question": QUESTION[cfg["language"]]},
                            ensure_ascii=False)},
                    ],
                    json_mode=True,
                    purpose="campaign_answer",
                )
                out = json.loads(raw)
            except Exception as e:  # keep going; the row is counted as missing
                out = {"answer": None, "why": f"error: {e}"[:200]}
        ans = str(out.get("answer", "")).strip().lower()
        return {**p, "answer": ans if ans in ("yes", "no") else None, "why": out.get("why", "")}

    return await asyncio.gather(*(ask(p) for p in personas))


def summarise(code: str, rows: list[dict]) -> dict:
    def share(sel):
        sel = [r for r in sel if r["answer"] in ("yes", "no")]
        return (round(100 * sum(r["answer"] == "yes" for r in sel) / len(sel), 1), len(sel)) if sel else (None, 0)

    out = {"total": share(rows)}
    for s in ("male", "female"):
        out[s] = share([r for r in rows if sex(r) == s])
    for lo, hi in AGE_GROUPS:
        key = f"{lo}-{hi}"
        out[key] = share([r for r in rows if age_group(r.get("age")) == key])
    return {
        k: {"panel": v[0], "n": v[1], "official": OFFICIAL[code][k],
            "diff": None if v[0] is None else round(v[0] - OFFICIAL[code][k], 1)}
        for k, v in out.items()
    }


async def main_async(args) -> None:
    from simulated_web_agent.agent import gpt
    from simulated_web_agent.agent.usage import ledger

    gpt.provider = "anthropic"
    gpt.embedding_provider = "local"
    ledger.start_job(args.budget)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    results = {}
    for code in args.countries:
        n = args.n_tr if code == "TR" else args.n
        rows = await run_country(code, n, args.seed)
        (out_dir / f"{code}_answers.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        results[code] = summarise(code, rows)
        print(code, json.dumps(results[code]["total"]), f"spent ${ledger.spent_usd():.3f}", flush=True)
    results["_cost_usd"] = round(ledger.spent_usd(), 4)
    (out_dir / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default="runs/benchmark_online_shopping")
    parser.add_argument("--countries", nargs="+", default=list(COUNTRIES))
    parser.add_argument("--n-tr", type=int, default=100)
    parser.add_argument("--n", type=int, default=60)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--budget", type=float, default=1.5)
    args = parser.parse_args()
    load_dotenv(".env", override=True)
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
