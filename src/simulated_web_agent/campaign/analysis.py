"""Turn persona answers into numbers. Pure functions, no model calls."""

from __future__ import annotations

from collections import Counter
from statistics import mean, stdev
from typing import Any, Optional

from .season import season
from .study import Study


def _share(flags: list[bool]) -> float:
    return sum(flags) / len(flags) if flags else 0.0


def _crossing(xs: list[float], a: list[float], b: list[float]) -> Optional[tuple[float, float]]:
    """Where curve a - b first changes sign, as (low, high) prices.

    Usually one point, linearly interpolated, so low == high. When the curves
    lie on top of each other for a while (say nobody finds a price too cheap
    or too expensive), every price in that stretch is a crossing.
    """
    diff = [x - y for x, y in zip(a, b)]
    before = None  # last index where the curves differ
    for i, d in enumerate(diff):
        if abs(d) < 1e-9:
            continue
        if before is not None and diff[before] * d < 0:
            if i - before > 1:
                return xs[before + 1], xs[i - 1]
            t = diff[before] / (diff[before] - d)
            x = xs[before] + t * (xs[i] - xs[before])
            return x, x
        before = i
    return None


def _middle(span: Optional[tuple[float, float]]) -> Optional[float]:
    return (span[0] + span[1]) / 2 if span else None


def van_westendorp(points: list[dict]) -> Optional[dict]:
    """Price sensitivity meter from (too_cheap, cheap, expensive, too_expensive).

    Curves at each price p, as shares of respondents:
      too_cheap(p)      answered too_cheap >= p   (falls with p)
      not_cheap(p)      1 - [cheap >= p]          (rises)
      expensive(p)      answered expensive <= p   (rises)
      not_expensive(p)  1 - expensive(p)          (falls)
      too_expensive(p)  answered too_expensive <= p (rises)
    Points: marginal cheapness (too_cheap x not_cheap), marginal expensiveness
    (too_expensive x not_expensive), optimal (too_cheap x too_expensive),
    indifference (not_cheap x not_expensive). The acceptable range runs from
    marginal cheapness to marginal expensiveness. Where two curves coincide over
    a stretch of prices, the point is its middle, not its lowest price; for the
    optimal point the stretch itself is returned as ``optimal_range``.
    """
    if len(points) < 5:
        return None
    values = sorted({v for p in points for v in p.values()})
    lo, hi = values[0], values[-1]
    if hi <= lo:
        return None
    steps = 120
    xs = [lo + (hi - lo) * i / steps for i in range(steps + 1)]
    n = len(points)
    too_cheap = [sum(p["too_cheap"] >= x for p in points) / n for x in xs]
    not_cheap = [1 - sum(p["cheap"] >= x for p in points) / n for x in xs]
    expensive = [sum(p["expensive"] <= x for p in points) / n for x in xs]
    not_expensive = [1 - e for e in expensive]
    too_expensive = [sum(p["too_expensive"] <= x for p in points) / n for x in xs]
    optimal = _crossing(xs, too_cheap, too_expensive)
    return {
        "n": n,
        "marginal_cheapness": _middle(_crossing(xs, too_cheap, not_cheap)),
        "marginal_expensiveness": _middle(_crossing(xs, too_expensive, not_expensive)),
        "optimal": _middle(optimal),
        "optimal_range": list(optimal) if optimal and optimal[1] > optimal[0] else None,
        "indifference": _middle(_crossing(xs, not_cheap, not_expensive)),
        "curves": {
            "price": xs,
            "too_cheap": too_cheap,
            "not_cheap": not_cheap,
            "not_expensive": not_expensive,
            "too_expensive": too_expensive,
        },
    }


def price_ladder(answers: list[dict], prices: list[float]) -> list[dict]:
    """Share of personas likely to buy (4 or 5 of 5) at each candidate price.

    No best price is picked: against real answers on 40 products, the panel
    found even normal prices too high, and the price it favoured was worse than
    simply keeping the market price (docs/benchmarks.md).
    """
    rows = []
    for price in prices:
        key = str(int(price)) if float(price).is_integer() else str(price)
        scores = [a["intent_at"].get(key) for a in answers if a.get("intent_at")]
        scores = [s for s in scores if s is not None]
        likely = _share([s >= 4 for s in scores])
        rows.append({"price": price, "n": len(scores), "likely_share": likely})
    return rows


def rank_ideas(answers: list[dict], ideas: list[str]) -> list[dict]:
    """Ideas by mean purchase likelihood (0-1), highest first.

    ``close_to_first`` marks ideas the panel does not clearly separate from the
    first one: the same personas' difference is within two standard errors.
    """
    rated = [a["ideas"] for a in answers if a.get("ideas")]
    rows = []
    for i, text in enumerate(ideas):
        key = f"I{i + 1}"
        scores = [r[key] for r in rated if r.get(key) is not None]
        if scores:
            rows.append({"key": key, "text": text, "n": len(scores), "likelihood": mean(scores) / 100})
    rows.sort(key=lambda r: -r["likelihood"])
    for row in rows:
        first = rows[0]["key"]
        gaps = [r[first] - r[row["key"]] for r in rated if r.get(first) is not None and r.get(row["key"]) is not None]
        row["close_to_first"] = row["key"] != first and (
            len(gaps) < 5 or mean(gaps) <= 2 * stdev(gaps) / len(gaps) ** 0.5
        )
    return rows


def analyze(study: Study, personas: list[dict], answers: list[dict]) -> dict[str, Any]:
    n = len(answers)
    interest = [a["interest"] for a in answers if a.get("interest") is not None]
    buy = Counter(a.get("would_buy") for a in answers if a.get("would_buy"))
    likelihood = [a["purchase_likelihood"] for a in answers if a.get("purchase_likelihood") is not None]
    result: dict[str, Any] = {
        "n": n,
        "interest_mean": mean(interest) if interest else None,
        # share of the panel expected to buy: the mean 0-100 likelihood, as 0-1
        "expected_buyers": mean(likelihood) / 100 if likelihood else None,
        "would_buy": {k: buy.get(k, 0) / n if n else 0 for k in ("yes", "maybe", "no")},
    }

    # by adopter segment
    seg: dict[str, list[str]] = {}
    for p, a in zip(personas, answers):
        if a.get("would_buy"):
            seg.setdefault(p.get("segment", "?"), []).append(a["would_buy"])
    result["by_segment"] = {
        s: {"n": len(v), "yes": v.count("yes") / len(v), "maybe": v.count("maybe") / len(v)}
        for s, v in seg.items()
    }

    if study.ask_price:
        points = [a["price"] for a in answers if a.get("price")]
        result["price"] = {
            "van_westendorp": van_westendorp(points),
            "ladder": price_ladder(answers, study.candidate_prices),
            "valid_answers": len(points),
        }
    if study.ask_timing:
        result["timing"] = season(study.country, study.shop)  # None outside Turkey
    if study.ask_ideas:
        result["ideas"] = rank_ideas(answers, study.ideas)
    if study.ask_concepts:
        keys = [f"C{i + 1}" for i in range(len(study.concepts))]
        concepts = []
        prefs = Counter(a["concepts"]["preferred"] for a in answers if a.get("concepts") and a["concepts"]["preferred"])
        total = sum(prefs.values())
        for k, text in zip(keys, study.concepts):
            ratings = [a["concepts"]["ratings"].get(k) for a in answers if a.get("concepts")]
            ratings = [r for r in ratings if r is not None]
            concepts.append(
                {
                    "key": k,
                    "text": text,
                    "mean_rating": mean(ratings) if ratings else None,
                    "preferred_share": prefs.get(k, 0) / total if total else 0,
                }
            )
        result["concepts"] = concepts
    if study.image:
        appeal = [
            a["image_reaction"]["appeal"]
            for a in answers
            if a.get("image_reaction") and a["image_reaction"]["appeal"] is not None
        ]
        scores = Counter(round(x) for x in appeal)
        result["image"] = {
            "n": len(appeal),
            "appeal_mean": mean(appeal) if appeal else None,
            "appeal": {s: scores[s] / len(appeal) if appeal else 0 for s in range(1, 6)},
        }
    if study.ask_channels:
        ch = Counter(c for a in answers for c in a.get("channels") or [])
        result["channels"] = {c: v / n for c, v in ch.most_common()} if n else {}
    return result
