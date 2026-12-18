"""Campaign study end to end with a fake model, plus the pure analysis."""

import asyncio
import json
import random

import pytest

from simulated_web_agent.agent.usage import BudgetExceeded
from simulated_web_agent.campaign import Study, estimate_cost, run_study
from simulated_web_agent.campaign.analysis import price_ladder, van_westendorp
from simulated_web_agent.campaign.audience import assign_segments
from simulated_web_agent.campaign.interview import clean_answer, concept_order


def make_study(**kw):
    base = dict(
        product_name="Kahve aboneliği",
        product_description="Her ay kapına gelen taze çekilmiş yerel kavrum kahve.",
        audience="İstanbul'da yaşayan, 25-40 yaş arası, evden çalışan beyaz yakalılar",
        personas=20,
        candidate_prices=[149, 249, 349],
        ask_concepts=True,
        concepts=["Her sabah taze kahve", "Kahvecide ödediğinin yarısına", "Yerel kavurmacıları destekle"],
        custom_questions=["Hediye olarak alır mısın?"],
    )
    base.update(kw)
    return Study.from_dict(base)


def fake_chat_factory(study):
    calls = []

    async def chat(messages, **kw):
        calls.append(kw.get("purpose"))
        req = json.loads(messages[1]["content"])
        if kw["purpose"] == "persona":
            return json.dumps(
                {
                    "personas": [
                        {"slot": s["slot"], "name": f"Kişi {s['slot']}", "age": s.get("age", 25 + s["slot"]), "occupation": "yazılımcı"}
                        for s in req["slots"]
                    ]
                }
            )
        if kw["purpose"] == "campaign_answer":
            r = random.Random(req["you_are"]["name"])
            base = r.choice([120, 180, 220, 300])
            return json.dumps(
                {
                    "interest": r.randint(1, 5),
                    "would_buy": r.choice(["yes", "maybe", "no", "no"]),
                    "price": {
                        "too_cheap": base * 0.4,
                        "cheap": base * 0.7,
                        "expensive": base * 1.2,
                        "too_expensive": base * 1.6,
                        "intent_at": {"149": r.randint(2, 5), "249": r.randint(1, 4), "349": r.randint(1, 3)},
                    },
                    "timing": {"best_month": r.choice([1, 9, 10, 11]), "why": "kış geliyor"},
                    "concepts": {"ratings": {"C1": 4, "C2": 3, "C3": 2}, "preferred": "C1", "why": "net"},
                    "channels": ["instagram", "search_engine", "not_a_channel"],
                    "hesitation": "Fiyat yüksek olabilir",
                    "convince": "Deneme paketi",
                    "custom": {"q1": "Belki"},
                    "quote": "Fena fikir değil ama pahalı.",
                }
            )
        if kw["purpose"] == "campaign_summary":
            assert "curves" not in json.dumps(req["stats"])  # long arrays kept out
            return json.dumps(
                {
                    "headline": "Fiyat 150-250 TL aralığında, sonbaharda başla.",
                    "findings": ["Panelin çoğu kararsız."],
                    "recommendations": {"price": "199 TL", "timing": "Eylül", "message": "C1", "channels": "Instagram"},
                    "next_steps": ["Gerçek müşterilerle ön sipariş testi"],
                    "cautions": ["Simüle panel"],
                }
            )
        raise AssertionError(kw)

    return chat, calls


def test_full_study_writes_report_and_files(tmp_path):
    study = make_study()
    chat, calls = fake_chat_factory(study)
    res = asyncio.run(run_study(study, out_dir=tmp_path, chat=chat))

    assert res["answered"] == 20 and res["partial"] is None
    assert calls.count("persona") == 3  # batches of 8
    assert calls.count("campaign_answer") == 40  # answers, then intent at candidate prices
    assert calls.count("campaign_summary") == 1
    for f in ("study.json", "personas.json", "answers.json", "analysis.json", "summary.json", "usage.json", "report.html"):
        assert (tmp_path / f).exists(), f

    stats = res["stats"]
    assert abs(sum(stats["would_buy"].values()) - 1) < 1e-9
    assert stats["price"]["van_westendorp"]["optimal"] is not None
    assert [r["price"] for r in stats["price"]["ladder"]] == [149, 249, 349]
    assert set(stats["channels"]) == {"instagram", "search_engine"}  # unknown dropped
    assert stats["concepts"][0]["preferred_share"] == 1.0

    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "Kahve aboneliği" in html and "Van Westendorp" in html and "<svg" in html
    assert "gerçek müşterilerden değil" in html  # disclaimer in Turkish
    assert "onclick='window.print()'>PDF olarak kaydet</button>" in html
    assert "@media print" in html and "@page" in html


def test_english_report(tmp_path):
    study = make_study(language="en", personas=6, ask_concepts=False, concepts=[])
    chat, _ = fake_chat_factory(study)
    asyncio.run(run_study(study, out_dir=tmp_path, chat=chat))
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "not real customers" in html and "lang='en'" in html
    assert ">Save as PDF</button>" in html and "PDF olarak kaydet" not in html


def test_budget_stop_still_writes_a_partial_report(tmp_path):
    study = make_study(personas=10)
    chat, _ = fake_chat_factory(study)
    n = {"answers": 0}

    async def limited(messages, **kw):
        if kw["purpose"] == "campaign_answer":
            n["answers"] += 1
            if n["answers"] > 4:
                raise BudgetExceeded("limit")
        return await chat(messages, **kw)

    res = asyncio.run(run_study(study, out_dir=tmp_path, chat=limited))
    assert res["partial"]
    assert (tmp_path / "report.html").exists()
    # the two interviews whose calls finished before the limit are kept
    assert res["answered"] == 2


def test_segment_mix_follows_adoption_shares():
    segs = assign_segments(100, seed=1)
    assert len(segs) == 100
    assert segs.count("early_majority") == 34 and segs.count("late_majority") == 34
    assert segs.count("innovator") in (2, 3)
    # most of the panel is not eager to try new things
    assert segs.count("late_majority") + segs.count("laggard") >= 49


def test_concepts_are_shown_in_varying_order():
    study = make_study()
    orders = {tuple(k for k, _ in concept_order(study, i)) for i in range(20)}
    assert len(orders) > 1


def test_clean_answer_rejects_out_of_order_prices_and_bad_values():
    study = make_study()
    a = clean_answer(
        {
            "interest": 9,
            "would_buy": "Definitely",
            "price": {"too_cheap": 300, "cheap": 100, "expensive": 200, "too_expensive": 400},
            "timing": {"best_month": 13},
            "concepts": {"ratings": {"C1": "4"}, "preferred": "C9"},
        },
        study,
    )
    assert a["interest"] is None and a["would_buy"] is None
    assert a["price"] is None
    assert a["timing"]["best_month"] is None
    assert a["concepts"]["ratings"]["C1"] == 4 and a["concepts"]["preferred"] is None


def test_van_westendorp_on_a_known_panel():
    pts = [{"too_cheap": 50, "cheap": 80, "expensive": 120, "too_expensive": 160} for _ in range(10)]
    vw = van_westendorp(pts)
    assert 50 <= vw["marginal_cheapness"] <= 120
    assert vw["marginal_cheapness"] <= vw["optimal"] <= vw["marginal_expensiveness"] <= 160


def test_price_ladder_picks_highest_revenue():
    answers = [{"intent_at": {"100": 5, "200": 4}}, {"intent_at": {"100": 5, "200": 2}}]
    rows = price_ladder(answers, [100, 200])
    assert rows[0]["likely_share"] == 1.0 and rows[1]["likely_share"] == 0.5
    assert rows[0]["revenue_index"] == rows[1]["revenue_index"] == 100
    assert sum(r["best"] for r in rows) == 1


def test_study_validation():
    with pytest.raises(ValueError):
        make_study(product_name=" ")
    with pytest.raises(ValueError):
        make_study(ask_concepts=True, concepts=["only one"])
    s = make_study(candidate_prices=[300, "100", 100, -5])
    assert s.candidate_prices == [100.0, 300.0]


def test_cost_estimate_scales_with_panel():
    small = estimate_cost(make_study(personas=10))
    big = estimate_cost(make_study(personas=200))
    assert small["low"] < small["expected"] < small["high"]
    assert big["expected"] > small["expected"]


def test_price_questions_do_not_show_candidate_prices(tmp_path):
    study = make_study(personas=4)
    chat, _ = fake_chat_factory(study)
    seen = []

    async def spy(messages, **kw):
        if kw["purpose"] == "campaign_answer":
            seen.append(messages[0]["content"])
        return await chat(messages, **kw)

    asyncio.run(run_study(study, out_dir=tmp_path, chat=spy))
    first = [s for s in seen if "too_expensive" in s]
    second = [s for s in seen if "intent_at" in s]
    assert len(first) == 4 and len(second) == 4
    assert all("249" not in s for s in first)  # open price questions come first, unanchored
    assert all("too_expensive" not in s for s in second)


def test_failed_persona_batch_is_retried_then_skipped(tmp_path):
    study = make_study(personas=16, candidate_prices=[], ask_concepts=False, concepts=[])
    chat, _ = fake_chat_factory(study)
    attempts = {"n": 0}

    async def flaky(messages, **kw):
        if kw["purpose"] == "persona":
            req = json.loads(messages[1]["content"])
            if 0 in [s["slot"] for s in req["slots"]]:  # first batch always fails
                attempts["n"] += 1
                raise ValueError("Invalid JSON in response")
        return await chat(messages, **kw)

    res = asyncio.run(run_study(study, out_dir=tmp_path, chat=flaky))
    assert attempts["n"] == 2  # asked twice, then left out
    assert res["answered"] == 8 and res["partial"] is None


def test_panel_hints_are_balanced():
    from simulated_web_agent.campaign.audience import profile_hints

    hints = profile_hints(30, seed=7)
    assert [h["age_band"] for h in hints].count("younger") == 10
    assert [h["income_band"] for h in hints].count("higher") == 10
    assert [h["gender_hint"] for h in hints].count("woman") == 15


def test_currency_is_escaped_in_report(tmp_path):
    study = make_study(personas=6, currency="<script>x</script>", ask_concepts=False, concepts=[])
    chat, _ = fake_chat_factory(study)
    asyncio.run(run_study(study, out_dir=tmp_path, chat=chat))
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "<script>x" not in html and "&lt;script&gt;x" in html
