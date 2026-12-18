"""Validation harness: how far is the panel from official survey results?

Builds panels exactly as a campaign study does, asks every persona several
yes/no questions from the Eurostat ICT household survey in one call, and
compares yes-shares with the official figures for persons aged 16-74, overall
and by sex, age, education and degree of urbanisation.

Indicators are split into a *tuning* set (allowed to drive prompt and persona
changes) and a *held-out* set (never used for decisions, only to check that a
change generalises). Official values come from a committed snapshot
(official_eurostat.json); refresh it from the free Eurostat API with
--refresh-official.

Run from the repo root (uses ANTHROPIC_API_KEY from .env):
    python -m benchmarks.eurostat --out runs/benchmark_eurostat
    python -m benchmarks.eurostat --mode probability --countries TR --n-tr 200
    python -m benchmarks.eurostat --refresh-official   # free, no API key
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import random
from pathlib import Path
from statistics import mean
from urllib.parse import urlencode
from urllib.request import urlopen

API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
SNAPSHOT = Path(__file__).with_name("official_eurostat.json")
MIN_N = 10  # groups with fewer panel answers are shown but left out of the MAE

TUNING, HELD_OUT = "tuning", "held_out"

# Wording follows the Eurostat model questionnaire; the reference period of
# each question must match the indicator's (I_BLT12: 12 months, rest: 3 months).
INDICATORS = {
    "I_BLT12": dict(
        dataset="isoc_ec_ib20", role=TUNING,
        en="In the last 12 months, have you bought or ordered goods or services over the internet for private use?",
        tr="Son 12 ayda internet üzerinden kişisel kullanımınız için mal veya hizmet satın aldınız ya da sipariş verdiniz mi?",
    ),
    "I_IUBK": dict(
        dataset="isoc_ci_ac_i", role=HELD_OUT,
        en="In the last 3 months, have you used internet banking (including mobile banking apps)?",
        tr="Son 3 ayda internet bankacılığı (mobil bankacılık uygulamaları dahil) kullandınız mı?",
    ),
    "I_IUSNET": dict(
        dataset="isoc_ci_ac_i", role=HELD_OUT,
        en="In the last 3 months, have you used social networks (e.g. creating a user profile, "
           "posting messages or other contributions on Facebook, Instagram, X, TikTok)?",
        tr="Son 3 ayda sosyal medya kullandınız mı (ör. profil oluşturma, Facebook, Instagram, X, "
           "TikTok gibi yerlerde mesaj veya başka içerik paylaşma)?",
    ),
    "I_IUSELL": dict(
        dataset="isoc_ci_ac_i", role=HELD_OUT,
        en="In the last 3 months, have you sold goods or services over the internet "
           "(e.g. via an online marketplace or auction site)?",
        tr="Son 3 ayda internet üzerinden mal veya hizmet sattınız mı (ör. bir online pazar yeri "
           "veya ikinci el satış sitesi aracılığıyla)?",
    ),
    "I_IUAI": dict(
        dataset="isoc_ai_iaiu", role=HELD_OUT,
        en="In the last 3 months, have you used any generative artificial intelligence tool "
           "(e.g. ChatGPT, Gemini, Copilot) for any purpose?",
        tr="Son 3 ayda herhangi bir amaçla üretken yapay zekâ araçlarından birini "
           "(ör. ChatGPT, Gemini, Copilot) kullandınız mı?",
    ),
}

# Eurostat ind_type code -> (breakdown dimension, label). All for persons 16-74.
GROUPS = {
    "IND_TOTAL": ("total", "Total"),
    "M_Y16_74": ("sex", "Men"),
    "F_Y16_74": ("sex", "Women"),
    "Y16_24": ("age", "16-24"),
    "Y25_34": ("age", "25-34"),
    "Y35_44": ("age", "35-44"),
    "Y45_54": ("age", "45-54"),
    "Y55_64": ("age", "55-64"),
    "Y65_74": ("age", "65-74"),
    "I0_2": ("education", "Low (ISCED 0-2)"),
    "I3_4": ("education", "Medium (ISCED 3-4)"),
    "I5_8": ("education", "High (ISCED 5-8)"),
    "IND_DEG1": ("urbanisation", "Cities"),
    "IND_DEG2": ("urbanisation", "Towns and suburbs"),
    "IND_DEG3": ("urbanisation", "Rural areas"),
}
AGE_GROUPS = [(16, 24), (25, 34), (35, 44), (45, 54), (55, 64), (65, 74)]
EDUCATION = {"low": "I0_2", "medium": "I3_4", "high": "I5_8"}
URBANISATION = {"city": "IND_DEG1", "town": "IND_DEG2", "rural": "IND_DEG3"}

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

OPTIONS = {"tr": ("evet", "hayır"), "en": ("yes", "no")}  # (yes, no)
YES = {"yes", "evet"}
NO = {"no", "hayır", "hayir"}

SYSTEM = """You are role-playing one real person answering an official household survey on internet use.
Answer only as this person would, from their age, education, where they live, job, income, habits and household.
Be honest: say what this person actually did, not what would be convenient or expected.
Someone who did not use the internet in the period asked about did not do any of these things.

{task}

Return JSON only, one key per question id: {shape}"""

TASK = {
    "direct": ("For each question answer with exactly one of its listed options.",
               '{"q1": "<one of the options>", "q2": ...}'),
    "probability": ("For each question give the likelihood, from 0 to 100, that this person did it in the "
                    "period asked about (0 = certainly not, 100 = certainly did).",
                    '{"q1": <0-100>, "q2": ...}'),
}


# ---------------------------------------------------------------- official data


def decode_jsonstat(data: dict) -> list[tuple[dict, float | None, str]]:
    """Flatten a Eurostat JSON-stat 2.0 response into (coordinates, value, flag)."""
    ids, sizes = data["id"], data["size"]
    codes = []
    for dim in ids:
        index = data["dimension"][dim]["category"]["index"]
        by_pos = {pos: code for code, pos in index.items()} if isinstance(index, dict) else dict(enumerate(index))
        codes.append(by_pos)
    values, status = data.get("value", {}), data.get("status", {})
    if isinstance(values, list):
        values = {str(i): v for i, v in enumerate(values)}
    cells = []
    for key in sorted(set(values) | set(status), key=int):
        flat, coords = int(key), {}
        for dim, size, by_pos in zip(reversed(ids), reversed(sizes), reversed(codes)):
            flat, pos = divmod(flat, size)
            coords[dim] = by_pos[pos]
        cells.append((coords, values.get(key), status.get(key, "")))
    return cells


def official_url(code: str, since: int) -> str:
    params = [("format", "JSON"), ("unit", "PC_IND"), ("indic_is", code), ("sinceTimePeriod", since)]
    params += [("geo", c) for c in COUNTRIES] + [("ind_type", g) for g in GROUPS]
    return f"{API}/{INDICATORS[code]['dataset']}?{urlencode(params)}"


def snapshot_entry(code: str, data: dict, url: str) -> dict:
    """Latest year with a total per country, with every available group value."""
    by_country: dict[str, dict[str, dict]] = {}
    for coords, value, flag in decode_jsonstat(data):
        cell = by_country.setdefault(coords["geo"], {}).setdefault(coords["time"], {})
        if value is not None:
            cell.setdefault("values", {})[coords["ind_type"]] = value
        if flag:
            cell.setdefault("flags", {})[coords["ind_type"]] = flag
    countries = {}
    for geo, years in by_country.items():
        with_total = [y for y, c in years.items() if "IND_TOTAL" in c.get("values", {})]
        if not with_total:
            continue
        year = max(with_total)
        cell = years[year]
        countries[geo] = {
            "year": int(year),
            "values": {g: cell["values"][g] for g in GROUPS if g in cell["values"]},
            **({"flags": cell["flags"]} if cell.get("flags") else {}),
        }
    return {
        "dataset": INDICATORS[code]["dataset"],
        "label": data["dimension"]["indic_is"]["category"]["label"].get(code, code),
        "source_url": url,
        "countries": dict(sorted(countries.items())),
    }


def refresh_official(path: Path = SNAPSHOT, since: int = 2024) -> dict:
    """Fetch every indicator from the Eurostat API (free, no key) and write the snapshot."""
    snapshot = {
        "source": "Eurostat dissemination API, ICT usage in households and by individuals (CC BY 4.0)",
        "retrieved": dt.date.today().isoformat(),
        "unit": "PC_IND: percentage of all individuals in the group (aged 16-74), internet users or not",
        "indicators": {},
    }
    for code in INDICATORS:
        url = official_url(code, since)
        with urlopen(url, timeout=60) as resp:
            snapshot["indicators"][code] = snapshot_entry(code, json.load(resp), url)
    path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return snapshot


def load_official(path: Path = SNAPSHOT) -> dict[str, dict[str, dict]]:
    """{country: {indicator: {"year", "values"}}} for the indicators the harness asks."""
    snapshot = json.loads(Path(path).read_text(encoding="utf-8"))
    out: dict[str, dict[str, dict]] = {}
    for code, entry in snapshot["indicators"].items():
        if code not in INDICATORS:
            continue
        for geo, cell in entry["countries"].items():
            out.setdefault(geo, {})[code] = {"year": cell["year"], "values": cell["values"]}
    return out


# ---------------------------------------------------------------- personas → groups


def age_group(age) -> str | None:
    try:
        a = int(age)
    except (TypeError, ValueError):
        return None
    return next((f"Y{lo}_{hi}" for lo, hi in AGE_GROUPS if lo <= a <= hi), None)


def sex(persona: dict) -> str | None:
    g = str(persona.get("gender", "")).strip().lower()
    if g.startswith(("k", "w", "f")):  # Kadın, woman, female
        return "F_Y16_74"
    if g.startswith(("e", "m")):  # Erkek, man, male
        return "M_Y16_74"
    return None


def groups_of(persona: dict) -> list[str]:
    """The Eurostat groups a persona counts in. Education and urbanisation are
    used only when the persona has them, so older panels just skip those rows."""
    found = [
        "IND_TOTAL",
        sex(persona),
        age_group(persona.get("age")),
        EDUCATION.get(str(persona.get("education", "")).strip().lower()),
        URBANISATION.get(str(persona.get("urbanisation", "")).strip().lower()),
    ]
    return [g for g in found if g]


# ---------------------------------------------------------------- asking


def question_layout(seed: int, pid, language: str, codes=tuple(INDICATORS)) -> list[dict]:
    """Questions in a per-persona random order, each with its yes/no options
    in random order, so neither position nor "yes first" can bias the panel."""
    rng = random.Random(f"{seed}:layout:{pid}")
    order = list(codes)
    rng.shuffle(order)
    layout = []
    for i, code in enumerate(order, 1):
        options = list(OPTIONS[language])
        rng.shuffle(options)
        layout.append({"id": f"q{i}", "code": code, "options": options})
    return layout


def parse_choice(value) -> bool | None:
    v = str(value or "").strip().lower()
    return True if v in YES else False if v in NO else None


def parse_probability(value) -> float | None:
    try:
        p = float(str(value).strip().rstrip("%"))
    except (TypeError, ValueError):
        return None
    return min(max(p, 0.0), 100.0) if p == p else None  # p == p drops NaN


def draw(seed: int, pid, code: str, probability: float) -> bool:
    """A seeded yes/no draw from a stated probability, independent of question order."""
    return random.Random(f"{seed}:draw:{pid}:{code}").random() * 100 < probability


def parse_answers(raw: dict, layout: list[dict], mode: str, seed: int, pid) -> dict:
    answers: dict[str, bool | None] = {}
    probabilities: dict[str, float | None] = {}
    for q in layout:
        value = raw.get(q["id"]) if isinstance(raw, dict) else None
        if mode == "probability":
            p = parse_probability(value)
            probabilities[q["code"]] = p
            answers[q["code"]] = None if p is None else draw(seed, pid, q["code"], p)
        else:
            answers[q["code"]] = parse_choice(value)
    return {"answers": answers, **({"probabilities": probabilities} if mode == "probability" else {})}


def build_messages(persona: dict, cfg: dict, layout: list[dict], mode: str) -> list[dict]:
    lang = cfg["language"]
    profile = {k: v for k, v in persona.items() if k not in ("id", "slot", "segment")}
    questions = [
        {"id": q["id"], "question": INDICATORS[q["code"]][lang], **({"options": q["options"]} if mode == "direct" else {})}
        for q in layout
    ]
    task, shape = TASK[mode]
    return [
        {"role": "system", "content": SYSTEM.format(task=task, shape=shape)},
        {"role": "user", "content": json.dumps(
            {"you_are": profile, "country": cfg["country"], "questions": questions}, ensure_ascii=False)},
    ]


async def run_country(code: str, n: int, seed: int, mode: str) -> list[dict]:
    from simulated_web_agent.agent import gpt
    from simulated_web_agent.agent.usage import BudgetExceeded
    from simulated_web_agent.campaign.audience import build_panel
    from simulated_web_agent.campaign.study import Study

    cfg = COUNTRIES[code]
    tr = cfg["language"] == "tr"
    study = Study(
        # Neutral framing: the panel should not be built around any one behaviour.
        product_name="Hanehalkı bilişim teknolojileri anketi" if tr else "Household ICT usage survey",
        product_description=("İnsanların interneti ve dijital hizmetleri nasıl kullandığına (ya da kullanmadığına) "
                             "dair resmi bir hanehalkı anketi." if tr else
                             "An official household survey on how people use (or do not use) the internet "
                             "and digital services."),
        category="household survey",
        personas=n,
        age_min=16,
        age_max=74,
        seed=seed,
        **cfg,
    )
    study.validate()
    personas = await build_panel(study, gpt.async_chat)
    sem = asyncio.Semaphore(8)

    async def ask(index: int, p: dict) -> dict:
        pid = p.get("id", index)
        layout = question_layout(seed, pid, cfg["language"])
        async with sem:
            try:
                raw = json.loads(await gpt.async_chat(
                    build_messages(p, cfg, layout, mode), json_mode=True, purpose="benchmark_answer"))
                error = None
            except BudgetExceeded:
                raise
            except Exception as e:  # keep going; the row counts as missing
                raw, error = {}, f"{e}"[:200]
        parsed = parse_answers(raw, layout, mode, seed, pid)
        return {**p, **parsed, "question_order": [q["code"] for q in layout],
                **({"error": error} if error else {})}

    return list(await asyncio.gather(*(ask(i, p) for i, p in enumerate(personas))))


# ---------------------------------------------------------------- scoring


def _mae(groups: dict, codes, min_n: int) -> float | None:
    diffs = [abs(groups[g]["diff"]) for g in codes
             if g in groups and groups[g]["diff"] is not None and groups[g]["n"] >= min_n]
    return round(mean(diffs), 1) if diffs else None


def summarise(rows: list[dict], official: dict[str, dict], min_n: int = MIN_N) -> dict:
    """Panel vs official per indicator and group, with MAE over groups with n >= min_n.

    official: {indicator: {"year", "values": {group: %}}} for one country."""
    memberships = [(r, set(groups_of(r))) for r in rows]
    dims: dict[str, list[str]] = {}
    for g, (dim, _) in GROUPS.items():
        dims.setdefault(dim, []).append(g)
    indicators = {}
    for code, spec in INDICATORS.items():
        if code not in official:
            continue
        ref = official[code]["values"]
        groups = {}
        for g in GROUPS:
            members = [r for r, gs in memberships if g in gs and r["answers"].get(code) is not None]
            if not members:
                continue
            share = round(100 * sum(r["answers"][code] for r in members) / len(members), 1)
            cell = {"panel": share, "official": ref.get(g), "n": len(members),
                    "diff": None if ref.get(g) is None else round(share - ref[g], 1)}
            probs = [r["probabilities"][code] for r in members if r.get("probabilities", {}).get(code) is not None]
            if probs:
                cell["mean_probability"] = round(mean(probs), 1)
            groups[g] = cell
        indicators[code] = {
            "role": spec["role"],
            "year": official[code]["year"],
            "groups": groups,
            "mae": _mae(groups, GROUPS, min_n),
            "mae_by_dimension": {d: m for d, gs in dims.items() if (m := _mae(groups, gs, min_n)) is not None},
        }
    return {
        "indicators": indicators,
        "mae": {role: _mean([i["mae"] for i in indicators.values() if i["role"] == role]) for role in (TUNING, HELD_OUT)},
        "answered": sum(any(v is not None for v in r["answers"].values()) for r in rows),
        "panel_size": len(rows),
    }


def _mean(values) -> float | None:
    values = [v for v in values if v is not None]
    return round(mean(values), 1) if values else None


def overall(countries: dict[str, dict]) -> dict:
    """Mean of the country MAEs, per role."""
    return {role: _mean([c["mae"][role] for c in countries.values()]) for role in (TUNING, HELD_OUT)}


def _fmt(v, signed=False) -> str:
    return "–" if v is None else (f"{v:+.1f}" if signed else f"{v:.1f}")


def to_markdown(results: dict) -> str:
    meta = results["meta"]
    lines = [
        "# Panel vs Eurostat ICT survey",
        "",
        f"Model `{meta['model']}`, mode `{meta['mode']}`, seed {meta['seed']}, cost ${meta['cost_usd']:.4f}, "
        f"official snapshot retrieved {meta['official_retrieved']}. Persons aged 16-74, % doing the activity. "
        f"MAE in percentage points over groups with n >= {meta['min_n']}.",
        "",
        f"**Overall MAE**: tuning {_fmt(results['overall']['tuning'])}, held-out {_fmt(results['overall']['held_out'])}",
    ]
    probability = meta["mode"] == "probability"
    for geo, c in results["countries"].items():
        dims = [d for d in dict.fromkeys(dim for dim, _ in GROUPS.values())
                if any(d in i["mae_by_dimension"] for i in c["indicators"].values())]
        lines += [
            "", f"## {geo}", "",
            f"MAE: tuning {_fmt(c['mae']['tuning'])}, held-out {_fmt(c['mae']['held_out'])} "
            f"({c['answered']}/{c['panel_size']} personas answered)",
            "",
            "| Indicator | Role | MAE | " + " | ".join(f"MAE {d}" for d in dims) + " |",
            "|" + "---|" * (3 + len(dims)),
        ]
        for code, ind in c["indicators"].items():
            lines.append(f"| {code} | {ind['role']} | {_fmt(ind['mae'])} | "
                         + " | ".join(_fmt(ind["mae_by_dimension"].get(d)) for d in dims) + " |")
        head = "| Indicator | Group | Panel % | Official % | Diff | n |" + (" Mean prob % |" if probability else "")
        lines += ["", head, "|" + "---|" * (6 + probability)]
        for code, ind in c["indicators"].items():
            for g, cell in ind["groups"].items():
                row = (f"| {code} ({ind['year']}) | {GROUPS[g][1]} | {_fmt(cell['panel'])} | {_fmt(cell['official'])} | "
                       f"{_fmt(cell['diff'], signed=True)} | {cell['n']} |")
                if probability:
                    row += f" {_fmt(cell.get('mean_probability'))} |"
                lines.append(row)
    return "\n".join(lines) + "\n"


def compact(geo: str, c: dict) -> str:
    totals = ", ".join(
        f"{code} {_fmt(i['groups'].get('IND_TOTAL', {}).get('panel'))}/{_fmt(i['groups'].get('IND_TOTAL', {}).get('official'))}"
        for code, i in c["indicators"].items()
    )
    return f"{geo}: MAE tuning {_fmt(c['mae']['tuning'])} held-out {_fmt(c['mae']['held_out'])} | total panel/official: {totals}"


# ---------------------------------------------------------------- CLI


async def main_async(args) -> None:
    from simulated_web_agent.agent import anthropic_provider, gpt
    from simulated_web_agent.agent.usage import BudgetExceeded, ledger

    gpt.provider = "anthropic"
    gpt.embedding_provider = "local"
    ledger.start_job(args.budget)
    official = load_official()
    retrieved = json.loads(SNAPSHOT.read_text(encoding="utf-8"))["retrieved"]
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    countries = {}
    for geo in args.countries:
        try:
            rows = await run_country(geo, args.n_tr if geo == "TR" else args.n, args.seed, args.mode)
        except BudgetExceeded as e:
            print(f"{geo}: stopped, {e}", flush=True)
            break
        (out_dir / f"{geo}_answers.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        countries[geo] = summarise(rows, official.get(geo, {}))
        print(compact(geo, countries[geo]), f"| spent ${ledger.spent_usd():.3f}", flush=True)
    results = {
        "meta": {
            "model": anthropic_provider.model_for("small"),
            "mode": args.mode,
            "seed": args.seed,
            "min_n": MIN_N,
            "cost_usd": round(ledger.spent_usd(), 4),
            "budget_usd": args.budget,
            "official_retrieved": retrieved,
            "run_date": dt.date.today().isoformat(),
            "indicators": {code: spec["role"] for code, spec in INDICATORS.items()},
        },
        "overall": overall(countries),
        "countries": countries,
    }
    (out_dir / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "results.md").write_text(to_markdown(results), encoding="utf-8")
    print(f"overall MAE: tuning {_fmt(results['overall']['tuning'])}, held-out {_fmt(results['overall']['held_out'])}"
          f" | cost ${results['meta']['cost_usd']:.4f} | {out_dir / 'results.md'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default="runs/benchmark_eurostat")
    parser.add_argument("--countries", nargs="+", default=list(COUNTRIES), choices=list(COUNTRIES))
    parser.add_argument("--n-tr", type=int, default=100)
    parser.add_argument("--n", type=int, default=60)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--mode", choices=list(TASK), default="probability")
    parser.add_argument("--budget", type=float, default=1.5)
    parser.add_argument("--refresh-official", action="store_true",
                        help="fetch the official figures from the Eurostat API into the snapshot and exit")
    args = parser.parse_args()
    if args.refresh_official:
        snapshot = refresh_official()
        print(f"wrote {SNAPSHOT} ({len(snapshot['indicators'])} indicators)")
        return
    from dotenv import load_dotenv

    load_dotenv(".env", override=True)
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
