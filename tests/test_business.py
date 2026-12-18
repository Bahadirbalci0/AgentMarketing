"""Business (B2B) panels: data, validation, drawing, persona dispatch and
report (fake chat only)."""

import asyncio
import json
from collections import Counter
from pathlib import Path

import pytest

from simulated_web_agent.campaign import Study, run_study
from simulated_web_agent.campaign import business as bz
from simulated_web_agent.campaign.audience import BUSINESS_SYSTEM, SYSTEM, build_panel
from simulated_web_agent.campaign.sitetest import SiteTest, persona_text, run_site_test


def study(**kw):
    base = dict(product_name="Kargo", product_description="E-ticaret için kargo entegrasyonu", audience="Firmalar", personas=10)
    base.update(kw)
    return Study.from_dict(base)


def spec(**kw):
    return {"sectors": [], "cities": [], **kw}


def size_shares(sectors=None) -> dict[str, float]:
    table = bz.data()["enterprises"]
    rows = [r for r in table["rows"] if not sectors or r[0] in sectors]
    totals = [sum(r[3 + i] for r in rows) for i in range(len(table["size_classes"]))]
    return {s: n / sum(totals) for s, n in zip(table["size_classes"], totals)}


# ---------------------------------------------------------------- data


def test_enterprise_table_adds_up():
    table = bz.data()["enterprises"]
    assert table["reference_year"] == 2024 and table["url"].startswith("https://ec.europa.eu/eurostat/")
    assert table["size_classes"] == ["0", "1-4", "5-9", "10+"]
    assert len(table["rows"]) == 17 and all(len(r) == 7 for r in table["rows"])
    assert sum(sum(r[3:]) for r in table["rows"]) == table["total"] == 3_966_943


def test_digital_indicators_cover_ten_plus_only():
    d = bz.data()["digital"]
    assert d["size_classes"] == ["10-49", "50-249", "250+", "10+"]
    assert all(len(v) == 4 for v in d["indicators_pct"].values())
    assert d["indicators_pct"]["sells_online_web_or_edi_2025"] == [16.4, 18.3, 29.7, 17.1]
    assert "fewer than 10" in d["coverage"]
    ctx = bz.context()
    assert ctx["official_ict_survey_pct_by_employees"]["uses_social_media"]["250+"] == 86.6


# ---------------------------------------------------------------- validation and matching


def test_customer_type_validation():
    assert study().customer_type == "individuals"
    assert study(customer_type=" Businesses ").customer_type == "businesses"
    with pytest.raises(ValueError, match="customer_type"):
        study(customer_type="companies")
    t = SiteTest.from_dict({"url": "https://a.b", "task": "x", "audience": "y", "customer_type": "both", "sectors": "imalat, g"})
    assert t.customer_type == "both" and t.sectors == ["C", "G"]


def test_sector_matching_and_unknown_error():
    assert bz.match_sectors(["g", "İmalat", "lojistik firmaları", "Construction"]) == ["C", "F", "G", "H"]
    assert study(sectors=["perakende"]).sectors == ["G"]
    with pytest.raises(ValueError, match="Uzay"):
        study(sectors=["Ticaret", "Uzay"])


@pytest.mark.parametrize(
    "text, codes",
    [
        ("Kargo gönderen e-ticaret satıcıları ve küçük üreticiler", ["C", "G"]),
        ("Online sellers and manufacturers shipping parcels", ["C", "G"]),
        ("Lojistik firmaları ve nakliyeciler", ["H"]),
        ("İstanbul'daki restoran ve kafeler", ["I"]),
        ("Kargo gönderen firmalar", []),  # what customers need is not their sector
    ],
)
def test_detect_sectors(text, codes):
    assert bz.detect_sectors(text) == codes


def test_split():
    assert bz.split(10, "individuals") == (10, 0)
    assert bz.split(10, "businesses") == (0, 10)
    assert bz.split(10, "both") == (5, 5)
    assert bz.split(3, "both") == (1, 2)


# ---------------------------------------------------------------- drawing


def test_draw_is_deterministic_and_follows_enterprise_counts():
    firms = bz.draw(400, spec(), seed=3)
    assert firms == bz.draw(400, spec(), seed=3)
    assert firms != bz.draw(400, spec(), seed=4)
    sizes = Counter(f["size"] for f in firms)
    for size, share in size_shares().items():
        assert abs(sizes[size] / 400 - share) < 0.015  # cells are section x size: small rounding per section
    sectors = Counter(f["sector"] for f in firms)
    assert sectors.most_common(1)[0][0] == "G"  # trade is the largest section
    cities = Counter(f["city"] for f in firms)
    assert 70 <= cities["İstanbul"] <= 77  # 18.3% of the population


def test_draw_respects_sectors_and_cities():
    firms = bz.draw(60, spec(sectors=[["C", "", ""], ["G", "", ""]], cities=["İzmir", "Bursa"]), seed=1)
    assert {f["sector"] for f in firms} == {"C", "G"}
    assert {f["city"] for f in firms} == {"İzmir", "Bursa"}
    sizes = Counter(f["size"] for f in firms)
    for size, share in size_shares({"C", "G"}).items():
        assert abs(sizes[size] - share * 60) <= 2


def test_roles_are_weighted_by_size():
    firms = bz.draw(3000, spec(), seed=5)
    by_size: dict[str, Counter] = {}
    for f in firms:
        by_size.setdefault(f["size"], Counter())[f["role"]] += 1
    assert set(by_size["0"]) == {"owner"}
    for size, roles in by_size.items():
        n = sum(roles.values())
        for role, weight in bz.ROLE_WEIGHTS[size].items():
            assert abs(roles[role] - weight * n) <= 1
    owners = {size: roles["owner"] / sum(roles.values()) for size, roles in by_size.items()}
    assert owners["0"] > owners["1-4"] > owners["5-9"] > owners["10+"]


def test_hints_outside_turkey():
    h = bz.hints(8, seed=2)
    assert h == bz.hints(8, seed=2)
    assert Counter(x["size"] for x in h) == {"1-9": 4, "10-49": 2, "50+": 2}
    assert all(x["role"] in bz.ROLE_WEIGHTS[x["size"]] for x in h)


# ---------------------------------------------------------------- panel dispatch


def fake_persona_chat(seen: list):
    async def chat(messages, **kw):
        req = json.loads(messages[1]["content"])
        seen.append((messages[0]["content"], req))
        return json.dumps(
            {"personas": [{"slot": x["slot"], "name": "A", "age": x.get("age", 44), "occupation": "Kurucu", "sector": "?"} for x in req["slots"]]}
        )

    return chat


def test_business_panel_uses_business_prompt_and_drawn_values():
    seen = []
    s = study(customer_type="businesses", audience="E-ticaret satıcıları", personas=6)
    panel = asyncio.run(build_panel(s, fake_persona_chat(seen)))
    system, req = seen[0]
    assert system == BUSINESS_SYSTEM.format(language_name="Turkish")
    assert "official_ict_survey_pct_by_employees" in req["business_context"]
    slots = {x["slot"]: x for x in req["slots"]}
    assert all(x["sector"] == "Toptan ve perakende ticaret" and x["role"] in ("owner", "purchasing", "operations") for x in slots.values())
    assert len(panel) == 6
    for p in panel:
        slot = slots[p["id"]]
        assert p["customer_type"] == "business" and p["sector"] == slot["sector"] and p["city"] == slot["city"]
        assert p["company_size"] == slot["employees"] and p["role"] == slot["role"]


def test_business_panel_outside_turkey_uses_hints_only():
    seen = []
    s = study(customer_type="businesses", country="Germany", currency="EUR", personas=4, sectors=["G"], language="en")
    asyncio.run(build_panel(s, fake_persona_chat(seen)))
    _, req = seen[0]
    assert "business_context" not in req
    assert all(set(x) == {"slot", "adopter_segment", "employees", "role"} for x in req["slots"])
    assert req["constraints"] == {"sectors": ["Wholesale and retail trade"]}


def test_both_panel_splits_and_numbers_ids_uniquely():
    seen, progress = [], []
    s = study(customer_type="both", personas=7)
    panel = asyncio.run(build_panel(s, fake_persona_chat(seen), lambda d, t: progress.append((d, t))))
    systems = Counter(system for system, _ in seen)
    assert systems[SYSTEM.format(language_name="Turkish")] == 1 and systems[BUSINESS_SYSTEM.format(language_name="Turkish")] == 1
    assert sorted(p["id"] for p in panel) == list(range(7))
    assert sum(p.get("customer_type") == "business" for p in panel) == 4
    assert all(p["id"] >= 3 for p in panel if p.get("customer_type") == "business")
    assert progress[-1] == (7, 7)


def test_individuals_panel_is_unchanged():
    seen = []
    asyncio.run(build_panel(study(personas=3), fake_persona_chat(seen)))
    system, req = seen[0]
    assert system == SYSTEM.format(language_name="Turkish") and "business_context" not in req
    assert all("age" in x and "sector" not in x for x in req["slots"])


# ---------------------------------------------------------------- report and site test


def run_fake_study(s: Study, out: Path) -> str:
    async def chat(messages, **kw):
        req = json.loads(messages[1]["content"])
        if kw["purpose"] == "persona":
            return json.dumps({"personas": [{"slot": x["slot"], "name": "C", "age": x.get("age", 40)} for x in req["slots"]]})
        if kw["purpose"] == "campaign_answer":
            return json.dumps({"interest": 3, "would_buy": "maybe", "channels": [], "quote": "Olabilir."})
        return json.dumps({"headline": "H", "findings": [], "recommendations": {}, "next_steps": [], "cautions": []})

    asyncio.run(run_study(s, out_dir=out, chat=chat))
    return (out / "report.html").read_text(encoding="utf-8")


def test_report_explains_business_panel(tmp_path):
    s = study(customer_type="both", personas=4, audience="E-ticaret satıcıları ve alıcıları", ask_price=False, ask_timing=False)
    html = run_fake_study(s, tmp_path)
    panel = json.loads((tmp_path / "panel.json").read_text(encoding="utf-8"))
    assert panel["customer_type"] == "both" and panel["split"] == {"individuals": 2, "businesses": 2}
    assert panel["business"]["sectors"][0][0] == "G" and panel["business"]["from_audience"]
    assert "Müşteri tipi: bireyler ve işletmeler (2 birey, 2 işletme)" in html
    assert "Bireyler: 18–70 yaş" in html and "İşletmeler: Toptan ve perakende ticaret (hedef kitle metninden)" in html
    assert "Eurostat bd_size 2024 (TÜİK) (2024)" in html and "resmi dijital kullanım verisi yoktur" in html


def test_report_for_businesses_outside_turkey(tmp_path):
    s = study(customer_type="businesses", country="Germany", currency="EUR", personas=2, language="en", ask_price=False, ask_timing=False)
    html = run_fake_study(s, tmp_path)
    assert "Customer type: businesses." in html and "come only from hints given to the model" in html


def test_site_test_builds_business_panel(tmp_path):
    test = SiteTest.from_dict({"url": "https://example.com", "task": "Teklif al", "audience": "Üreticiler", "personas": 2, "customer_type": "businesses"})
    seen = []

    async def chat(messages, **kw):
        if kw["purpose"] == "persona":
            return await fake_persona_chat(seen)(messages, **kw)
        return json.dumps({"completed": "yes", "ease": 4, "confusing": [], "liked": [], "would_continue": "yes", "quote": "İyi."})

    async def fake_sessions(agents, start_url, max_steps, on_progress):
        assert all("Sector: İmalat" in a["persona"] and "Company size:" in a["persona"] for a in agents)
        return [None for _ in agents]

    asyncio.run(run_site_test(test, out_dir=tmp_path, chat=chat, run_sessions=fake_sessions))
    assert seen[0][0] == BUSINESS_SYSTEM.format(language_name="Turkish")


def test_persona_text_includes_company_fields():
    text = persona_text({"name": "Ali", "occupation": "Kurucu", "company": "Yıldız Tekstil", "budget_authority": "Son karar onda"})
    assert text == "Name: Ali\nOccupation: Kurucu\nCompany: Yıldız Tekstil\nBudget authority: Son karar onda"
