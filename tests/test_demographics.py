"""Panel demographics from Turkish population data: data, detection, drawing,
and how the campaign panel and report use them (fake chat only)."""

import asyncio
import json
from collections import Counter

import pytest

from simulated_web_agent.campaign import Study, run_study
from simulated_web_agent.campaign import demographics as dm
from simulated_web_agent.campaign.audience import build_panel
from simulated_web_agent.campaign.sitetest import SiteTest


def study(**kw):
    base = dict(product_name="Kahve", product_description="Taze kahve aboneliği", audience="Kahve sevenler", personas=10)
    base.update(kw)
    return Study.from_dict(base)


def spec(**kw):
    return {"age_min": 18, "age_max": 70, "gender": "any", "cities": [], **kw}


# ---------------------------------------------------------------- data


def test_province_table_is_complete():
    prov = dm.data()["provinces"]
    assert len(prov["rows"]) == 81
    assert sum(p for _, p in prov["rows"]) == prov["total"] == 86_092_168
    assert prov["reference_date"] == "2025-12-31" and prov["url"].startswith("https://")


def test_age_sex_table_is_consistent():
    table = dm.data()["age_sex"]
    rows = table["rows"]
    assert rows[0][0] == 15 and rows[-1][:2] == [85, 95]
    assert all(a[1] + 1 == b[0] for a, b in zip(rows, rows[1:]))  # contiguous 5-year groups
    adults = sum(f + m for _, _, f, m in rows)
    assert 0.7 < adults / table["total_population"] < 0.85  # 15+ share of all ages


# ---------------------------------------------------------------- matching and detection


def test_fold_and_is_turkey():
    assert dm.fold("İSTANBUL'da Iğdır Şişli") == "istanbul'da igdir sisli"
    assert all(dm.is_turkey(c) for c in ("Türkiye", "TURKIYE", "turkey", "TR", " Türkiye "))
    assert not dm.is_turkey("Germany")


def test_canonical_cities_and_unknown_error():
    assert dm.canonical_cities(["istanbul", "IZMIR", "Urfa", "İstanbul"]) == ["İstanbul", "İzmir", "Şanlıurfa"]
    with pytest.raises(ValueError, match="Gotham"):
        dm.canonical_cities(["Ankara", "Gotham"])


@pytest.mark.parametrize(
    "text, ages",
    [
        ("İstanbul'da yaşayan, 25-40 yaş arası beyaz yakalılar", (25, 40)),
        ("25–40 yaş", (25, 40)),
        ("remote workers aged 25-40 in London", (25, 40)),
        ("people 25 to 40 years old", (25, 40)),
        ("10-20 yaş", (15, 20)),  # clamped to the data range
        ("2024-25 sezonu", None),
        ("Genç girişimciler", None),
    ],
)
def test_detect_age(text, ages):
    assert dm.detect_age(text) == ages


def test_detect_cities_with_suffixes_and_without_false_positives():
    text = "İstanbul'da, Ankara'daki ve İzmirde yaşayan Bursalı annelere"
    assert dm.detect_cities(text) == ["İstanbul", "Ankara", "İzmir", "Bursa"]
    assert dm.detect_cities("istanbulda oturanlar") == ["İstanbul"]
    # ordinary words that are also province names, and look-alike prefixes
    assert dm.detect_cities("aydın kesim, ordu mensupları, van drivers, Konyaaltı sahili") == []
    assert dm.detect_cities("Van'da ve Aydın'da yaşayanlar") == ["Van", "Aydın"]


@pytest.mark.parametrize(
    "text, gender",
    [
        ("Çalışan anneler", "female"),
        ("kadınlar için", "female"),
        ("women aged 30-45", "female"),
        ("Babaanneler", "female"),
        ("sales channels", "any"),
        ("erkek öğrenciler", "male"),
        ("young fathers", "male"),
        ("kadın ve erkek sporcular", "any"),
        ("beyaz yakalılar", "any"),
    ],
)
def test_detect_gender(text, gender):
    assert dm.detect_gender(text) == gender


def test_resolve_detects_and_explicit_fields_win():
    s = study(audience="İzmir'de yaşayan 25-40 yaş arası anneler")
    r = dm.resolve(s)
    assert (r["age_min"], r["age_max"], r["gender"], r["cities"]) == (25, 40, "female", ["İzmir"])
    assert set(r["from_audience"]) == {"age", "gender", "cities"}

    s = study(audience="İzmir'de yaşayan 25-40 yaş arası anneler", age_min=30, gender="male", cities=["ankara"])
    r = dm.resolve(s)
    assert (r["age_min"], r["age_max"], r["gender"], r["cities"]) == (30, 70, "male", ["Ankara"])
    assert r["from_audience"] == []

    r = dm.resolve(study())
    assert (r["age_min"], r["age_max"], r["gender"], r["cities"]) == (18, 70, "any", [])
    assert [s["reference_date"] for s in r["sources"]] == ["2025-01-01", "2025-12-31"]


def test_study_validates_panel_filters():
    assert study(cities="istanbul, Ankara").cities == ["İstanbul", "Ankara"]
    assert study(age_min="", age_max="40").age_max == 40
    for bad in ({"age_min": 10}, {"age_min": 50, "age_max": 30}, {"gender": "x"}, {"cities": ["Atlantis"]}):
        with pytest.raises(ValueError):
            study(**bad)
    assert study(country="Germany", cities=["Berlin"]).cities == ["Berlin"]  # not checked outside Turkey
    t = SiteTest.from_dict({"url": "https://a.b", "task": "x", "audience": "y", "cities": ["izmir"], "gender": "female"})
    assert t.cities == ["İzmir"] and t.gender == "female"


# ---------------------------------------------------------------- drawing


def test_draw_is_deterministic_and_follows_population():
    people = dm.draw(100, spec(), seed=3)
    assert people == dm.draw(100, spec(), seed=3)
    assert people != dm.draw(100, spec(), seed=4)
    cities = Counter(p["city"] for p in people)
    assert cities["İstanbul"] in (18, 19)  # 18.3% of the population
    assert cities["Ankara"] in (6, 7)
    assert all(18 <= p["age"] <= 70 for p in people)
    sexes = Counter(p["gender"] for p in people)
    assert 45 <= sexes["female"] <= 55


def test_draw_respects_filters():
    people = dm.draw(50, spec(age_min=25, age_max=27, gender="female", cities=["İzmir", "Bursa"]), seed=1)
    assert len(people) == 50
    assert all(25 <= p["age"] <= 27 and p["gender"] == "female" for p in people)
    assert Counter(p["city"] for p in people) == {"İzmir": 29, "Bursa": 21}  # 58% / 42%


def test_small_panels_vary_between_seeds():
    panels = {tuple(p["city"] for p in dm.draw(3, spec(), seed=s)) for s in range(20)}
    assert len(panels) > 1


# ---------------------------------------------------------------- panel and report


def test_panel_uses_drawn_values_and_retries_wrong_ages(tmp_path):
    s = study(personas=6, audience="Kadınlar", ask_concepts=False)
    asked = []

    async def chat(messages, **kw):
        req = json.loads(messages[1]["content"])
        asked.append(req["slots"])
        first = len(asked) == 1
        # first answer gets every age wrong; the retry echoes the slots
        return json.dumps(
            {"personas": [{"slot": x["slot"], "name": "A", "age": 99 if first else str(x["age"]), "city": "X"} for x in req["slots"]]}
        )

    panel = asyncio.run(build_panel(s, chat))
    assert len(asked) == 2 and len(panel) == 6
    slots = {x["slot"]: x for x in asked[0]}
    assert all("age_band" not in x and "gender_hint" not in x and "income_band" not in x for x in slots.values())
    for p in panel:
        assert p["age"] == slots[p["id"]]["age"] and isinstance(p["age"], int)
        assert p["gender"] == "Kadın" and p["city"] == slots[p["id"]]["city"]
        assert p["education"] == slots[p["id"]]["education"] and p["urbanisation"] == slots[p["id"]]["urbanisation"]


def test_ungrounded_country_panel_keeps_hints_and_applies_gender_filter():
    s = study(country="United States", currency="USD", personas=4, gender="male", age_min=30, age_max=40)
    seen = {}

    async def chat(messages, **kw):
        req = json.loads(messages[1]["content"])
        seen.update(req)
        return json.dumps({"personas": [{"slot": x["slot"], "name": "B", "age": 50} for x in req["slots"]]})

    panel = asyncio.run(build_panel(s, chat))
    assert len(panel) == 4
    assert all(x["gender_hint"] == "man" and "age_band" in x for x in seen["slots"])
    assert seen["constraints"] == {"age_range": [30, 40]}


def test_report_explains_how_the_panel_was_built(tmp_path):
    s = study(personas=4, audience="İstanbul'da yaşayan 25-40 yaş arası kişiler", ask_price=False, ask_timing=False)

    async def chat(messages, **kw):
        req = json.loads(messages[1]["content"])
        if kw["purpose"] == "persona":
            return json.dumps({"personas": [{"slot": x["slot"], "name": "C", "age": x["age"]} for x in req["slots"]]})
        if kw["purpose"] == "campaign_answer":
            return json.dumps({"interest": 3, "would_buy": "maybe", "channels": [], "quote": "Olabilir."})
        return json.dumps({"headline": "H", "findings": [], "recommendations": {}, "next_steps": [], "cautions": []})

    asyncio.run(run_study(s, out_dir=tmp_path, chat=chat))
    panel = json.loads((tmp_path / "panel.json").read_text(encoding="utf-8"))
    assert panel["cities"] == ["İstanbul"] and panel["age_min"] == 25
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "Panel nasıl kuruldu" in html and "25–40 yaş" in html and "TÜİK ADNKS 2025 (2025-12-31)" in html
    assert "bir varsayımdır" in html
