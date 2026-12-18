"""Code-drawn education, urbanisation and employment from the committed
Eurostat/TÜİK snapshot: data, drawing, panel slots and report (fake chat
only, no network)."""

import asyncio
import json
from collections import Counter

import pytest

from simulated_web_agent.campaign import Study, run_study
from simulated_web_agent.campaign import demographics as dm
from simulated_web_agent.campaign import grounding as gr
from simulated_web_agent.campaign.audience import SYSTEM, build_panel

COUNTRIES = ("TR", "DE", "FR", "IT")


def study(**kw):
    base = dict(product_name="Kahve", product_description="Taze kahve aboneliği", audience="Kahve sevenler", personas=10)
    base.update(kw)
    return Study.from_dict(base)


def spec(country="TR", **kw):
    return {"age_min": 18, "age_max": 70, "gender": "any", "cities": [], "country": country, **kw}


def frac(people, key, value, where=lambda p: True):
    group = [p for p in people if where(p)]
    return sum(p[key] == value for p in group) / len(group)


def expected(people, table_shares, values, value):
    """Mean drawing probability of ``value`` over these people."""
    return sum(table_shares(p)[values.index(value)] for p in people) / len(people)


@pytest.fixture(scope="module")
def big():
    return {code: gr.draw(10_000, spec(code), seed=1) for code in COUNTRIES}


# ---------------------------------------------------------------- data


def test_snapshot_has_every_table_with_sources():
    d = gr.data()
    assert d["retrieved"] and "CC BY 4.0" in d["licence"]
    for code in COUNTRIES:
        country = d["countries"][code]
        for key in gr.ATTRIBUTE_TABLES + (() if code == "TR" else ("age_sex",)):
            assert country[key]["reference_year"] >= 2024 and country[key]["query"].startswith("https://")
        assert len(country["education"]["rows"]) == len(country["labour"]["rows"]) - 2 == 24  # 15-74 / 15-95, by sex
    assert d["countries"]["TR"]["urbanisation"]["rows"][0][3:] == [67.5, 15.8, 16.8]
    assert "age_sex" not in d["countries"]["TR"]  # Turkey's comes from TÜİK in tr_population.json


def test_snapshot_uses_no_ict_survey_table():
    """Accuracy is validated against the ICT usage survey (isoc_*), so no
    persona attribute may come from it, nor any behaviour indicator."""
    text = gr.DATA_FILE.read_text(encoding="utf-8").lower()
    assert "isoc" not in text and "internet" not in text and "i_blt" not in text
    datasets = {s["dataset"] for s in gr.data()["sources"].values()}
    assert all(code.startswith(("demo_", "lfsa_")) for code in datasets), datasets
    assert set(gr.data()["countries"]["DE"]) == {"age_sex", *gr.ATTRIBUTE_TABLES}


@pytest.mark.parametrize(
    "name, code",
    [("Türkiye", "TR"), ("Germany", "DE"), ("Almanya", "DE"), ("deutschland", "DE"), ("Fransa", "FR"),
     ("FRANCE", "FR"), ("Italia", "IT"), ("İtalya", "IT"), ("United States", None), ("", None)],
)  # fmt: skip
def test_country_code(name, code):
    assert gr.country_code(name) == code


# ---------------------------------------------------------------- drawing


def test_draw_is_deterministic_and_keeps_the_base_draw():
    people = gr.draw(200, spec(), seed=3)
    assert people == gr.draw(200, spec(), seed=3)
    assert people != gr.draw(200, spec(), seed=4)
    assert [{k: p[k] for k in ("age", "gender", "city")} for p in people] == dm.draw(200, spec(), seed=3)
    for p in people:
        assert p["education"] in gr.EDUCATION and p["urbanisation"] in gr.URBANISATION and p["employment"] in gr.EMPLOYMENT


def test_turkey_urbanisation_follows_tuik_and_istanbul_is_city(big):
    people = big["TR"]
    urb = Counter(p["urbanisation"] for p in people)
    assert urb["city"] / len(people) == pytest.approx(0.675, abs=0.015)
    assert urb["town"] / len(people) == pytest.approx(0.158, abs=0.015)
    assert urb["rural"] / len(people) == pytest.approx(0.168, abs=0.015)
    assert {p["urbanisation"] for p in people if p["city"] == "İstanbul"} == {"city"}
    assert frac(people, "urbanisation", "city", lambda p: p["city"] != "İstanbul") < 0.62
    assert gr.urbanisation_shares("TR", 40, "male", "Bayburt")[2] > 0.168


@pytest.mark.parametrize("code", COUNTRIES)
def test_marginal_shares_follow_the_tables(big, code):
    people, country = big[code], gr.data()["countries"][code]
    for value in gr.EDUCATION:
        want = expected(people, lambda p: gr.shares(country["education"]["rows"], p["age"], p["gender"]), gr.EDUCATION, value)
        assert frac(people, "education", value) == pytest.approx(want, abs=0.015), value
    for value in gr.EMPLOYMENT:
        want = expected(people, lambda p: gr.shares(country["labour"]["rows"], p["age"], p["gender"]), gr.EMPLOYMENT, value)
        assert frac(people, "employment", value) == pytest.approx(want, abs=0.015), value
    if code != "TR":
        assert all("city" not in p for p in people)
        for value in gr.URBANISATION:
            want = expected(people, lambda p: gr.urbanisation_shares(code, p["age"], p["gender"]), gr.URBANISATION, value)
            assert frac(people, "urbanisation", value) == pytest.approx(want, abs=0.015), value


def test_age_and_sex_shape_the_attributes(big):
    people = big["TR"]
    old = lambda p: p["age"] >= 65  # noqa: E731
    assert frac(people, "employment", "inactive", old) > 0.75
    assert frac(people, "education", "low", old) > 0.7 > 0.4 > frac(people, "education", "low", lambda p: 25 <= p["age"] <= 34)
    women, men = (frac(people, "employment", "employed", lambda p, s=s: 25 <= p["age"] <= 54 and p["gender"] == s) for s in ("female", "male"))
    assert women < men
    assert frac(big["DE"], "education", "high") > frac(big["IT"], "education", "high")


def test_resolve_cites_every_source():
    r = gr.resolve(study())
    labels = [s["label"] for s in r["sources"]]
    assert r["country"] == "TR" and labels[:2] == ["Eurostat demo_pjangroup (TÜİK ADNKS 2024)", "TÜİK ADNKS 2025"]
    assert "Eurostat lfsa_pgaed" in labels and "Eurostat lfsa_pganws" in labels and any("DEGURBA" in x for x in labels)
    r = gr.resolve(study(country="Almanya", currency="EUR", cities=["Berlin"]))
    assert r["country"] == "DE" and r["cities"] == ["Berlin"]
    assert [s["label"] for s in r["sources"]] == ["Eurostat demo_pjangroup", "Eurostat lfsa_pgaed", "Eurostat lfsa_pgauws", "Eurostat lfsa_pganws"]
    assert gr.resolve(study(country="United States")) is None


# ---------------------------------------------------------------- panel and report

LEAK_WORDS = ("internet", "online", "shop", "purchas", "buy", "commerce", "order", "basket", "alışveriş", "satın")


def echo_chat(seen):
    async def chat(messages, **kw):
        req = json.loads(messages[1]["content"])
        seen.append(req)
        return json.dumps({"personas": [{"slot": x["slot"], "name": "A", "age": x.get("age", 40)} for x in req["slots"]]})

    return chat


@pytest.mark.parametrize("country", ["Türkiye", "Germany"])
def test_panel_slots_carry_the_attributes_and_no_benchmark_answers(country):
    s = study(country=country, personas=12, age_min=60, age_max=75)
    seen = []
    panel = asyncio.run(build_panel(s, echo_chat(seen)))
    slots = [x for req in seen for x in req["slots"]]
    assert len(panel) == len(slots) == 12
    for x in slots:
        assert {"age", "gender", "education", "urbanisation", "employment"} <= set(x)
        assert ("city" in x) == (country == "Türkiye") and "income_band" not in x
        text = json.dumps(x, ensure_ascii=False).lower()
        assert not any(w in text for w in LEAK_WORDS), x
    assert "constraints" not in seen[0]  # ages are drawn exactly, no range constraint needed
    for p in panel:
        slot = slots[p["id"]]
        assert (p["education"], p["urbanisation"], p["employment"]) == (slot["education"], slot["urbanisation"], slot["employment"])


def test_persona_rules_tie_the_persona_to_the_attributes():
    assert "education, urbanisation or employment" in SYSTEM
    assert "education and settlement type must shape" in SYSTEM
    assert "internet" not in SYSTEM.lower() and "online" not in SYSTEM.lower()


def test_report_names_the_attributes_and_sources_for_another_country(tmp_path):
    s = study(country="Germany", currency="EUR", language="en", personas=3, ask_price=False, ask_timing=False)

    async def chat(messages, **kw):
        req = json.loads(messages[1]["content"])
        if kw["purpose"] == "persona":
            return json.dumps({"personas": [{"slot": x["slot"], "name": "C", "age": x["age"]} for x in req["slots"]]})
        if kw["purpose"] == "campaign_answer":
            return json.dumps({"interest": 3, "would_buy": "maybe", "channels": [], "quote": "Maybe."})
        return json.dumps({"headline": "H", "findings": [], "recommendations": {}, "next_steps": [], "cautions": []})

    asyncio.run(run_study(s, out_dir=tmp_path, chat=chat))
    assert json.loads((tmp_path / "panel.json").read_text(encoding="utf-8"))["country"] == "DE"
    personas = json.loads((tmp_path / "personas.json").read_text(encoding="utf-8"))
    assert all(p["education"] in gr.EDUCATION for p in personas)
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "How the panel was built" in html and "Germany" in html and "all of Turkey" not in html
    assert "Eurostat demo_pjangroup (2025)" in html and "Eurostat lfsa_pgaed (2025)" in html
    assert "settlement type" in html and "an assumption" in html and "İstanbul" not in html
