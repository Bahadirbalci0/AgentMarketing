"""Pure parts of the Eurostat validation harness (no network, no model calls)."""

import json
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmarks import eurostat as eu  # noqa: E402


def row(age, gender, answers, **extra):
    return {"age": age, "gender": gender, "answers": answers, **extra}


# ---------------------------------------------------------------- official snapshot


def test_decode_jsonstat_uses_category_index_not_request_order():
    data = {
        "id": ["geo", "ind_type", "time"],
        "size": [2, 2, 1],
        "dimension": {
            "geo": {"category": {"index": {"TR": 0, "DE": 1}}},
            "ind_type": {"category": {"index": {"Y65_74": 1, "IND_TOTAL": 0}}},
            "time": {"category": {"index": {"2026": 0}}},
        },
        "value": {"0": 56.0, "1": 9.6, "3": 62.8},
        "status": {"2": "u"},
    }
    cells = {(c["geo"], c["ind_type"]): (v, f) for c, v, f in eu.decode_jsonstat(data)}
    assert cells == {
        ("TR", "IND_TOTAL"): (56.0, ""),
        ("TR", "Y65_74"): (9.6, ""),
        ("DE", "IND_TOTAL"): (None, "u"),
        ("DE", "Y65_74"): (62.8, ""),
    }


def test_snapshot_entry_takes_latest_year_with_a_total():
    data = {
        "id": ["indic_is", "ind_type", "geo", "time"],
        "size": [1, 2, 1, 2],
        "dimension": {
            "indic_is": {"category": {"index": {"I_IUBK": 0}, "label": {"I_IUBK": "Internet banking"}}},
            "ind_type": {"category": {"index": {"IND_TOTAL": 0, "I0_2": 1}}},
            "geo": {"category": {"index": {"TR": 0}}},
            "time": {"category": {"index": {"2025": 0, "2026": 1}}},
        },
        "value": {"0": 65.7, "1": 69.2, "2": 40.0},  # 2026 has no I0_2 value
    }
    entry = eu.snapshot_entry("I_IUBK", data, "http://x")
    assert entry["dataset"] == "isoc_ci_ac_i"
    assert entry["label"] == "Internet banking"
    assert entry["countries"]["TR"] == {"year": 2026, "values": {"IND_TOTAL": 69.2}}


def test_load_official_parses_snapshot(tmp_path):
    path = tmp_path / "official.json"
    path.write_text(json.dumps({
        "retrieved": "2026-12-18",
        "indicators": {
            "I_BLT12": {"dataset": "isoc_ec_ib20", "countries": {"TR": {"year": 2026, "values": {"IND_TOTAL": 56.03}}}},
            "I_UNUSED": {"dataset": "x", "countries": {"TR": {"year": 2026, "values": {"IND_TOTAL": 1}}}},
        },
    }), encoding="utf-8")
    assert eu.load_official(path) == {"TR": {"I_BLT12": {"year": 2026, "values": {"IND_TOTAL": 56.03}}}}


def test_committed_snapshot_covers_every_indicator_and_country():
    official = eu.load_official()
    for geo in eu.COUNTRIES:
        for code in eu.INDICATORS:
            values = official[geo][code]["values"]
            assert "IND_TOTAL" in values and set(values) <= set(eu.GROUPS)
            assert all(0 <= v <= 100 for v in values.values())
    assert official["TR"]["I_BLT12"]["values"]["IND_TOTAL"] == pytest.approx(56.03)


def test_every_indicator_has_one_role_and_both_languages():
    roles = Counter(spec["role"] for spec in eu.INDICATORS.values())
    assert roles[eu.TUNING] == 1 and roles[eu.HELD_OUT] >= 3
    for spec in eu.INDICATORS.values():
        assert spec["en"].endswith("?") and spec["tr"].endswith("?")


# ---------------------------------------------------------------- groups


def test_groups_of_reads_optional_education_and_urbanisation():
    assert eu.groups_of({"age": 70, "gender": "Kadın"}) == ["IND_TOTAL", "F_Y16_74", "Y65_74"]
    assert eu.groups_of({"age": "30", "gender": "man", "education": "High", "urbanisation": "rural"}) == [
        "IND_TOTAL", "M_Y16_74", "Y25_34", "I5_8", "IND_DEG3"]
    assert eu.groups_of({"age": 80, "gender": "?", "education": "phd"}) == ["IND_TOTAL"]


# ---------------------------------------------------------------- asking


def test_question_layout_is_seeded_and_randomised():
    a = eu.question_layout(7, 3, "tr")
    assert a == eu.question_layout(7, 3, "tr")
    assert [q["id"] for q in a] == ["q1", "q2", "q3", "q4", "q5"]
    assert sorted(q["code"] for q in a) == sorted(eu.INDICATORS)
    assert all(sorted(q["options"]) == ["evet", "hayır"] for q in a)
    layouts = [eu.question_layout(7, pid, "en") for pid in range(200)]
    first_codes = Counter(layout[0]["code"] for layout in layouts)
    yes_first = sum(q["options"][0] == "yes" for layout in layouts for q in layout)
    assert set(first_codes) == set(eu.INDICATORS)
    assert 0.4 < yes_first / (200 * len(eu.INDICATORS)) < 0.6
    assert eu.question_layout(8, 3, "tr") != a or eu.question_layout(7, 4, "tr") != a


def test_parse_choice_accepts_both_languages():
    assert [eu.parse_choice(v) for v in ("Evet", " yes", "HAYIR", "no", "maybe", None)] == [
        True, True, False, False, None, None]


def test_probability_draw_is_deterministic_and_calibrated():
    assert eu.draw(7, 1, "I_IUBK", 50) == eu.draw(7, 1, "I_IUBK", 50)
    assert not any(eu.draw(7, pid, "I_IUBK", 0) for pid in range(100))
    assert all(eu.draw(7, pid, "I_IUBK", 100) for pid in range(100))
    share = sum(eu.draw(7, pid, "I_IUAI", 30) for pid in range(4000)) / 4000
    assert share == pytest.approx(0.30, abs=0.03)


def test_parse_answers_probability_mode_records_probabilities_and_draws():
    layout = eu.question_layout(7, 1, "en")
    raw = {q["id"]: v for q, v in zip(layout, ["100", 0, "35%", "n/a", 250])}
    parsed = eu.parse_answers(raw, layout, "probability", 7, 1)
    probs = {q["code"]: p for q, p in zip(layout, [100.0, 0.0, 35.0, None, 100.0])}
    assert parsed["probabilities"] == probs
    assert parsed["answers"][layout[0]["code"]] is True
    assert parsed["answers"][layout[1]["code"]] is False
    assert parsed["answers"][layout[3]["code"]] is None
    assert parsed == eu.parse_answers(raw, layout, "probability", 7, 1)


def test_parse_answers_direct_mode_maps_ids_back_to_indicators():
    layout = eu.question_layout(7, 1, "tr")
    raw = {layout[0]["id"]: "evet", layout[1]["id"]: "hayır"}
    parsed = eu.parse_answers(raw, layout, "direct", 7, 1)
    assert "probabilities" not in parsed
    assert parsed["answers"][layout[0]["code"]] is True
    assert parsed["answers"][layout[1]["code"]] is False
    assert parsed["answers"][layout[2]["code"]] is None


def test_build_messages_hides_codes_and_options_follow_mode():
    persona = {"id": 1, "slot": 1, "segment": "laggard", "age": 70, "gender": "Kadın"}
    layout = eu.question_layout(7, 1, "tr")
    direct = eu.build_messages(persona, eu.COUNTRIES["TR"], layout, "direct")
    payload = json.loads(direct[1]["content"])
    assert payload["you_are"] == {"age": 70, "gender": "Kadın"}
    assert [q["options"] for q in payload["questions"]] == [q["options"] for q in layout]
    assert not any(code in direct[1]["content"] for code in eu.INDICATORS)
    prob = eu.build_messages(persona, eu.COUNTRIES["TR"], layout, "probability")
    assert all("options" not in q for q in json.loads(prob[1]["content"])["questions"])
    assert "0 to 100" in prob[0]["content"]


# ---------------------------------------------------------------- scoring


def official_tr():
    return {
        "I_BLT12": {"year": 2026, "values": {"IND_TOTAL": 50.0, "F_Y16_74": 40.0, "Y65_74": 10.0}},
        "I_IUBK": {"year": 2026, "values": {"IND_TOTAL": 70.0}},
    }


def test_summarise_shares_diffs_and_mae():
    rows = (
        [row(70, "Kadın", {"I_BLT12": True, "I_IUBK": True})] * 6
        + [row(70, "Kadın", {"I_BLT12": False, "I_IUBK": None})] * 4
        + [row(30, "Erkek", {"I_BLT12": False, "I_IUBK": False})] * 2
    )
    s = eu.summarise(rows, official_tr())
    blt = s["indicators"]["I_BLT12"]
    assert blt["groups"]["IND_TOTAL"] == {"panel": 50.0, "official": 50.0, "n": 12, "diff": 0.0}
    assert blt["groups"]["F_Y16_74"]["diff"] == 20.0
    assert blt["groups"]["Y65_74"] == {"panel": 60.0, "official": 10.0, "n": 10, "diff": 50.0}
    # Men (n=2) and 25-34 (n=2) have no official value or too few answers.
    assert blt["groups"]["M_Y16_74"]["official"] is None and blt["groups"]["M_Y16_74"]["diff"] is None
    assert blt["mae"] == pytest.approx((0 + 20 + 50) / 3, abs=0.05)
    assert blt["mae_by_dimension"] == {"total": 0.0, "sex": 20.0, "age": 50.0}
    bk = s["indicators"]["I_IUBK"]
    assert bk["groups"]["IND_TOTAL"]["n"] == 8  # None answers are not counted
    assert bk["mae"] is None  # n = 8 < MIN_N
    assert s["mae"] == {"tuning": blt["mae"], "held_out": None}
    assert (s["answered"], s["panel_size"]) == (12, 12)
    assert "I_IUSNET" not in s["indicators"]  # no official value for it


def test_summarise_mean_probability_and_overall():
    rows = [row(40, "man", {"I_BLT12": True}, probabilities={"I_BLT12": 80.0})] * 5 + [
        row(40, "man", {"I_BLT12": False}, probabilities={"I_BLT12": 20.0})] * 5
    s = eu.summarise(rows, {"I_BLT12": {"year": 2026, "values": {"IND_TOTAL": 40.0}}})
    assert s["indicators"]["I_BLT12"]["groups"]["IND_TOTAL"]["mean_probability"] == 50.0
    assert s["mae"]["tuning"] == 10.0
    assert eu.overall({"TR": s, "DE": {"mae": {"tuning": 20.0, "held_out": None}}}) == {"tuning": 15.0, "held_out": None}


def test_markdown_and_compact_render():
    rows = [row(70, "Kadın", {"I_BLT12": True, "I_IUBK": False})] * 10
    c = eu.summarise(rows, official_tr())
    results = {
        "meta": {"model": "m", "mode": "direct", "seed": 7, "cost_usd": 0.1, "official_retrieved": "2026-12-18", "min_n": 10},
        "overall": eu.overall({"TR": c}),
        "countries": {"TR": c},
    }
    md = eu.to_markdown(results)
    assert "## TR" in md and "| I_BLT12 (2026) | 65-74 | 100.0 | 10.0 | +90.0 | 10 |" in md
    assert "MAE age" in md
    assert eu.compact("TR", c).startswith("TR: MAE tuning")
