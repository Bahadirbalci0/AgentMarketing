"""Attributes drawn in code from official statistics, so the panel is not
left to the model's picture of a typical (educated, urban) customer.

For each person, given the age and sex already drawn, we draw:

- education (low | medium | high = ISCED 0-2 | 3-4 | 5-8) from the
  age x sex table (Eurostat lfsa_pgaed, Labour Force Survey);
- urbanisation (city | town | rural = degree of urbanisation) from the
  age x sex table (lfsa_pgauws); Eurostat has no such split for Turkey, so
  Turkey uses TÜİK's national DEGURBA split, with İstanbul residents always
  in a city and the other provinces adjusted so the national split holds;
- employment (employed | unemployed | inactive) from the age x sex table
  (lfsa_pganws).

The three are drawn independently of each other given age and sex. They are
characteristics, not answers: nothing comes from the ICT usage survey (the
isoc_* tables the panel is validated against) or describes buying or any
other behaviour a study might ask about. Figures are national shares, an
assumption rather than the distribution of a product's customers. The data
is a committed snapshot written by scripts/fetch_eurostat_grounding.py.
"""

from __future__ import annotations

import json
import random
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import demographics

DATA_FILE = Path(__file__).with_name("eurostat_grounding.json")
EDUCATION = ("low", "medium", "high")
URBANISATION = ("city", "town", "rural")
EMPLOYMENT = ("employed", "unemployed", "inactive")
ATTRIBUTE_TABLES = ("education", "urbanisation", "labour")
# Country names as typed in the app (folded: lowercase ASCII), by Eurostat code.
COUNTRY_NAMES = {
    "TR": {"tr", "turkiye", "turkey", "turkei", "turquie", "turchia"},
    "DE": {"de", "germany", "deutschland", "almanya", "allemagne", "germania"},
    "FR": {"fr", "france", "fransa", "frankreich", "francia"},
    "IT": {"it", "italy", "italia", "italya", "italie", "italien"},
}
# Provinces taken to lie entirely in a city (assumption: TÜİK publishes no
# province-level split; İstanbul is one continuous metropolitan area).
ALWAYS_CITY = {"TR": ("İstanbul",)}


@lru_cache(maxsize=1)
def data() -> dict[str, Any]:
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


def country_code(country: str) -> str | None:
    """Eurostat code of a country with grounding data, from its name in
    Turkish, English or the local language; None for any other country."""
    name = demographics.fold(country or "").strip()
    return next((code for code, names in COUNTRY_NAMES.items() if name in names and code in data()["countries"]), None)


def _source(key: str, code: str) -> dict[str, str]:
    table = data()["countries"][code][key]
    if "source" in table:  # TÜİK figures stored with their own citation
        label, source, url = "TÜİK ADNKS 2025 kent-kır (DEGURBA)", table["source"], table["url"]
    else:
        src = data()["sources"][key]
        label, source, url = f"Eurostat {src['dataset']}", src["label"], src["url"]
    return {"label": label, "source": source, "url": url, "reference_date": str(table["reference_year"])}


def resolve(study) -> dict[str, Any] | None:
    """Who to draw (see demographics.resolve) plus the country code and the
    sources of every table used; None for a country without grounding data."""
    code = country_code(study.country)
    if code is None:
        return None
    spec = demographics.resolve(study)
    head = spec["sources"] if code == "TR" else [_source("age_sex", code)]
    return {**spec, "country": code, "sources": head + [_source(k, code) for k in ATTRIBUTE_TABLES]}


def draw(n: int, spec: dict[str, Any], seed: int) -> list[dict[str, Any]]:
    """n people with age, gender, (in Turkey) city and the drawn attributes."""
    code = spec["country"]
    age_sex = None if code == "TR" else data()["countries"][code]["age_sex"]["rows"]
    return attributes(demographics.draw(n, spec, seed, age_sex=age_sex), code, seed)


def shares(rows: list[list], age: int, sex: str) -> list[float]:
    """Shares in the row for this age and sex; ages past the table use its
    last band (education has no 75+ group, so 75+ use the 70-74 shares)."""
    rows = [r for r in rows if r[2] == sex]
    counts = next((r for r in rows if r[0] <= age <= r[1]), rows[-1])[3:]
    return [c / sum(counts) for c in counts]


def urbanisation_shares(code: str, age: int, sex: str, city: str | None = None) -> list[float]:
    national = shares(data()["countries"][code]["urbanisation"]["rows"], age, sex)
    fixed = ALWAYS_CITY.get(code, ())
    if city is None or not fixed:
        return national
    if city in fixed:
        return [1.0, 0.0, 0.0]
    # the rest of the country, so that the national split still holds
    provinces = dict(demographics.data()["provinces"]["rows"])
    s = sum(provinces[c] for c in fixed) / demographics.data()["provinces"]["total"]
    rest = [max(p - (s if u == "city" else 0.0), 0.0) for p, u in zip(national, URBANISATION)]
    return [r / sum(rest) for r in rest]


def attributes(people: list[dict[str, Any]], code: str, seed: int) -> list[dict[str, Any]]:
    """The people with education, urbanisation and employment added;
    deterministic for a given seed and independent of the age/sex/city draw."""
    country = data()["countries"][code]
    rng = random.Random(f"grounding:{seed}")
    out = []
    for p in people:
        age, sex = p["age"], p["gender"]
        education = rng.choices(EDUCATION, shares(country["education"]["rows"], age, sex))[0]
        urbanisation = rng.choices(URBANISATION, urbanisation_shares(code, age, sex, p.get("city")))[0]
        employment = rng.choices(EMPLOYMENT, shares(country["labour"]["rows"], age, sex))[0]
        out.append({**p, "education": education, "urbanisation": urbanisation, "employment": employment})
    return out
