"""Campaign study end to end with a fake model, plus the pure analysis."""

import asyncio
import json
import random

import pytest

from simulated_web_agent.agent.usage import BudgetExceeded
from simulated_web_agent.campaign import Study, estimate_cost, run_study
from simulated_web_agent.campaign.analysis import (
    price_ladder,
    rank_ideas,
    van_westendorp,
)
from simulated_web_agent.campaign.audience import assign_segments
from simulated_web_agent.campaign.interview import (
    MAYBE_FROM,
    answer_schema,
    clean_answer,
    concept_order,
    derive_would_buy,
    intent_schema,
)
from simulated_web_agent.campaign.runner import stop_kind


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
                    "purchase_likelihood": r.choice([5, 20, 40, 70]),
                    "would_buy": r.choice(["yes", "maybe", "no", "no"]),
                    "price": {
                        "too_cheap": base * 0.4,
                        "cheap": base * 0.7,
                        "expensive": base * 1.2,
                        "too_expensive": base * 1.6,
                        "intent_at": {"149": r.randint(2, 5), "249": r.randint(1, 4), "349": r.randint(1, 3)},
                    },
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
    assert 0 < stats["expected_buyers"] < 1
    assert "Beklenen alıcı oranı" in html and "6 ayda" in html
    answers = json.loads((tmp_path / "answers.json").read_text(encoding="utf-8"))
    assert all(a["purchase_likelihood"] in (5, 20, 40, 70) and a["stated_would_buy"] for a in answers)
    assert "onclick='window.print()'>PDF olarak kaydet</button>" in html
    assert "@media print" in html and "@page" in html


def test_english_report(tmp_path):
    study = make_study(language="en", personas=6, ask_concepts=False, concepts=[])
    chat, _ = fake_chat_factory(study)
    asyncio.run(run_study(study, out_dir=tmp_path, chat=chat))
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "not real customers" in html and "lang='en'" in html
    assert "Expected buyers" in html and "within 6 months" in html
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
            "concepts": {"ratings": {"C1": "4"}, "preferred": "C9"},
        },
        study,
    )
    assert a["interest"] is None and a["would_buy"] is None
    assert a["price"] is None
    assert a["concepts"]["ratings"]["C1"] == 4 and a["concepts"]["preferred"] is None


def test_van_westendorp_on_a_known_panel():
    pts = [{"too_cheap": 50, "cheap": 80, "expensive": 120, "too_expensive": 160} for _ in range(10)]
    vw = van_westendorp(pts)
    assert 50 <= vw["marginal_cheapness"] <= 120
    assert vw["marginal_cheapness"] <= vw["optimal"] <= vw["marginal_expensiveness"] <= 160


def test_price_ladder_reports_shares_without_picking_a_price():
    answers = [{"intent_at": {"100": 5, "200": 4}}, {"intent_at": {"100": 5, "200": 2}}]
    rows = price_ladder(answers, [100, 200])
    assert rows[0]["likely_share"] == 1.0 and rows[1]["likely_share"] == 0.5
    assert all(set(r) == {"price", "n", "likely_share"} for r in rows)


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


def test_would_buy_is_drawn_from_likelihood_and_reproducible():
    draws = [derive_would_buy(40, "yes", seed=7, persona_id=i) for i in range(400)]
    assert draws == [derive_would_buy(40, "yes", seed=7, persona_id=i) for i in range(400)]
    assert set(draws) == {"yes", "maybe"}  # non-buyers at 40 are "maybe"
    assert 0.3 < draws.count("yes") / 400 < 0.5  # buys about 40% of the time
    assert derive_would_buy(40, None, seed=8, persona_id=0) in ("yes", "maybe")
    low = {derive_would_buy(MAYBE_FROM - 1, "yes", seed=7, persona_id=i) for i in range(200)}
    assert low == {"yes", "no"}
    assert derive_would_buy(0, "yes", 7, 1) == "no" and derive_would_buy(100, "no", 7, 1) == "yes"


def test_missing_or_bad_likelihood_falls_back_to_stated_answer():
    study = make_study()
    for bad in (None, "", "lots", 140, -3):
        a = clean_answer({"purchase_likelihood": bad, "would_buy": "Maybe"}, study, persona_id=3)
        assert a["purchase_likelihood"] is None
        assert a["would_buy"] == a["stated_would_buy"] == "maybe"
    a = clean_answer({"purchase_likelihood": "100%", "would_buy": "no"}, study, persona_id=3)
    assert a["purchase_likelihood"] == 100 and a["would_buy"] == "yes" and a["stated_would_buy"] == "no"


def test_option_and_price_order_varies_by_persona_but_is_stable():
    def orders(study, pid):
        schema = answer_schema(study, [], pid)
        return schema["would_buy"], schema["channels"], tuple(intent_schema(study, pid)["intent_at"])

    study = make_study(candidate_prices=[100, 200, 300, 400])
    seen = [orders(study, i) for i in range(20)]
    assert seen == [orders(study, i) for i in range(20)]  # same seed, same order
    for part in range(3):
        assert len({s[part] for s in seen}) > 1  # differs between personas
    assert sorted(seen[0][2], key=float) == ["100", "200", "300", "400"]
    reseeded = make_study(candidate_prices=[100, 200, 300, 400], seed=8)
    assert seen != [orders(reseeded, i) for i in range(20)]


def test_van_westendorp_uses_the_middle_when_curves_do_not_cross_at_one_point():
    # nobody rejects any price between about 69 (too cheap) and 300 (too expensive)
    pts = [
        {"too_cheap": 50 + i, "cheap": 90 + i, "expensive": 200 + i, "too_expensive": 300 + i}
        for i in range(20)
    ]
    vw = van_westendorp(pts)
    low, high = vw["optimal_range"]
    assert 69 <= low <= 75 and 295 <= high <= 300
    assert vw["optimal"] == pytest.approx((low + high) / 2)
    assert vw["marginal_cheapness"] < vw["indifference"] < vw["marginal_expensiveness"]


def _provider_error(status, message):
    e = RuntimeError(message)
    e.status_code = status
    return e


@pytest.mark.parametrize(
    "error, kind",
    [
        (BudgetExceeded("limit"), "limit"),
        (_provider_error(400, "Your credit balance is too low to access the API"), "provider"),
        (_provider_error(429, "insufficient_quota"), "provider"),
        (_provider_error(401, "invalid x-api-key"), "provider"),
        (_provider_error(429, "rate limit, slow down"), None),
        (_provider_error(400, "image could not be processed"), None),
        (ValueError("Invalid JSON in response"), None),
    ],
)
def test_stop_kind(error, kind):
    assert stop_kind(error) == kind


def _out_of_credit_after(study, n_ok, purpose="campaign_answer"):
    chat, _ = fake_chat_factory(study)
    calls = {"n": 0}

    async def limited(messages, **kw):
        if kw["purpose"] == purpose:
            calls["n"] += 1
            if calls["n"] > n_ok:
                raise _provider_error(400, "Your credit balance is too low")
        return await chat(messages, **kw)

    return limited, calls


def test_credit_running_out_stops_the_run_and_is_reported(tmp_path):
    study = make_study(personas=10, language="en")
    chat, calls = _out_of_credit_after(study, 4)
    res = asyncio.run(run_study(study, out_dir=tmp_path, chat=chat))
    assert res["partial_kind"] == "provider" and "credit balance" in res["partial"]
    assert res["answered"] == 2 and res["requested"] == 10
    assert calls["n"] == 5  # no further calls after the first refusal
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "API provider refused" in html and "2 of the 10 personas" in html
    assert "spending limit was reached" not in html


def test_credit_running_out_before_any_answer_is_an_error(tmp_path):
    study = make_study(personas=10)
    chat, _ = _out_of_credit_after(study, 0)
    with pytest.raises(RuntimeError, match="credit balance"):
        asyncio.run(run_study(study, out_dir=tmp_path, chat=chat))


def test_credit_running_out_at_the_summary_is_reported(tmp_path):
    study = make_study(personas=10)
    chat, _ = _out_of_credit_after(study, 0, purpose="campaign_summary")
    res = asyncio.run(run_study(study, out_dir=tmp_path, chat=chat))
    assert res["partial_kind"] == "provider" and res["answered"] == 10


def test_report_gives_no_price_or_month_advice(tmp_path):
    study = make_study()
    chat, _ = fake_chat_factory(study)
    seen = {}

    async def spy(messages, **kw):
        seen.setdefault(kw["purpose"], []).append(messages)
        return await chat(messages, **kw)

    asyncio.run(run_study(study, out_dir=tmp_path, chat=spy))
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    # the summary model never sees the price answers or months, and its price and month advice is not shown
    stats = json.loads(seen["campaign_summary"][0][1]["content"])["stats"]
    assert "price" not in stats and "timing" not in stats
    assert "199 TL" not in html
    assert "Bu bölüm bir fiyat önerisi değildir" in html
    assert "Optimal fiyat" not in html and "en yüksek gelir" not in html
    assert all("best_month" not in m[0]["content"] for m in seen["campaign_answer"])
    assert "100 gerçek başlık testinde" in html


def test_busiest_months_come_from_official_data(tmp_path):
    study = make_study(personas=3, shop="G476")
    chat, _ = fake_chat_factory(study)
    res = asyncio.run(run_study(study, out_dir=tmp_path, chat=chat))
    assert res["stats"]["timing"]["top"][0] == 9  # books and stationery: back to school
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "Eurostat" in html and "Kitap, kırtasiye" in html

    abroad = make_study(personas=3, country="Germany", currency="EUR", language="en")
    chat, _ = fake_chat_factory(abroad)
    res = asyncio.run(run_study(abroad, out_dir=tmp_path / "de", chat=chat))
    assert res["stats"]["timing"] is None
    assert "no official monthly sales data" in (tmp_path / "de" / "report.html").read_text(encoding="utf-8")
    with pytest.raises(ValueError):
        make_study(shop="nope")


def test_ideas_are_ranked_in_their_own_question(tmp_path):
    ideas = ["Filtre kahve aboneliği", "Soğuk demleme seti", "<b>Hediye</b> kutusu"]
    study = make_study(ask_ideas=True, ideas=ideas)
    chat, _ = fake_chat_factory(study)
    orders = set()

    async def with_ideas(messages, **kw):
        req = json.loads(messages[1]["content"])
        if "items" in req:
            assert "product" not in req  # ideas are judged without the main product
            orders.add(tuple(req["items"]))
            n = len(req["you_are"]["name"])
            return json.dumps({"I1": 20 + n % 2, "I2": "60%", "I3": 59 + n % 3})
        assert "Soğuk demleme seti" not in messages[1]["content"]
        return await chat(messages, **kw)

    res = asyncio.run(run_study(study, out_dir=tmp_path, chat=with_ideas))
    rows = res["stats"]["ideas"]
    assert len(orders) > 1  # shown in a different order to different personas
    assert rows[-1]["key"] == "I1" and not rows[-1]["close_to_first"]
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "Ürün fikri karşılaştırması" in html and "&lt;b&gt;Hediye" in html and "<b>Hediye</b>" not in html
    with pytest.raises(ValueError):
        make_study(ask_ideas=True, ideas=["tek"])


def test_rank_ideas_marks_what_the_panel_cannot_separate():
    noisy = [{"ideas": {"I1": 50 + (20 if i % 2 else -20), "I2": 51 - (20 if i % 2 else -20), "I3": 5}} for i in range(20)]
    rows = rank_ideas([*noisy, {"ideas": {"I1": None, "I2": None, "I3": None}}], ["a", "b", "c"])
    assert [r["key"] for r in rows] == ["I2", "I1", "I3"]
    assert [r["close_to_first"] for r in rows] == [False, True, False]
    assert rows[0]["n"] == 20 and rank_ideas([], ["a", "b"]) == []
