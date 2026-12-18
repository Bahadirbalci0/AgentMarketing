"""Download the official tables behind the panel's code-drawn attributes.

Writes src/simulated_web_agent/campaign/eurostat_grounding.json, a committed
snapshot the app reads at runtime (the app itself never calls Eurostat).
Run it again to refresh the data:

    python scripts/fetch_eurostat_grounding.py

Tables per country, from the free Eurostat API (no key), latest complete year:
- demo_pjangroup: population by 5-year age group and sex (not for Turkey,
  whose age/sex table lives in tr_population.json);
- lfsa_pgaed: population by educational attainment, 5-year age group and sex;
- lfsa_pgauws: population by degree of urbanisation, age and sex (Eurostat has
  no such split for Turkey, which uses TÜİK's national figures instead);
- lfsa_pganws: population by labour status, age and sex.

Nothing comes from the ICT usage survey (isoc_* tables): accuracy is checked
against that survey, so personas must not be built from it.
"""

from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path
from typing import Callable

API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
OUT = Path(__file__).resolve().parents[1] / "src/simulated_web_agent/campaign/eurostat_grounding.json"
COUNTRIES = ["TR", "DE", "FR", "IT"]
SINCE = 2021
BANDS = [(a, a + 4) for a in range(15, 75, 5)]  # 15-19 ... 70-74
SEXES = {"F": "female", "M": "male"}
DEGREES = {"DEG1": "city", "DEG2": "town", "DEG3": "rural"}
EDUCATION = {"ED0-2": "low", "ED3_4": "medium", "ED5-8": "high"}
LABOUR = {"EMP": "employed", "UNE": "unemployed", "INAC": "inactive"}
# Eurostat's LFS has no degree-of-urbanisation split for Turkey, so Turkey uses
# TÜİK's own DEGURBA-based split for 31.12.2025 (national only, no age/sex).
TR_URBANISATION = {
    "reference_year": 2025,
    "source": "TÜİK, Adrese Dayalı Nüfus Kayıt Sistemi Sonuçları 2025 (9 Feb 2026), MAKS/DEGURBA kent-kır classification",
    "url": "https://veriportali.tuik.gov.tr/tr/press/53899",
    "via": "https://www.alomaliye.com/2026/02/09/2025-yili-turkiye-nufusu-86-milyon-92-bin-168-kisi-oldu/",
    "unit": "% of population",
    "columns": ["age_from", "age_to", "sex", *DEGREES.values()],
    "rows": [[15, 95, sex, 67.5, 15.8, 16.8] for sex in SEXES.values()],
}


class Missing(Exception):
    pass


class Cells:
    """One year of a Eurostat JSON-stat table, looked up by category codes."""

    def __init__(self, dims: list[str], values: dict[tuple, float]):
        self.dims, self.values = dims, values

    def get(self, **want: str) -> float | None:
        pos = {self.dims.index(d): c for d, c in want.items()}
        hits = [v for k, v in self.values.items() if all(k[i] == c for i, c in pos.items())]
        return hits[0] if len(hits) == 1 else None

    def need(self, **want: str) -> float:
        value = self.get(**want)
        if value is None:
            raise Missing(str(want))
        return value


def fetch(dataset: str, params: dict) -> tuple[dict[int, Cells], str]:
    """All years of the query, newest first, and the query URL."""
    query = [("format", "JSON"), ("sinceTimePeriod", str(SINCE))]
    for key, value in params.items():
        query += [(key, v) for v in (value if isinstance(value, list) else [value])]
    url = API + dataset + "?" + urllib.parse.urlencode(query)
    with urllib.request.urlopen(url, timeout=60) as response:
        doc = json.load(response)
    if "error" in doc:
        raise RuntimeError(f"{dataset}: {doc['error']}")
    dims = doc["id"]
    codes = [sorted(doc["dimension"][d]["category"]["index"], key=doc["dimension"][d]["category"]["index"].get) for d in dims]
    t = dims.index("time")
    years: dict[int, dict[tuple, float]] = {}
    for flat, value in doc["value"].items():
        flat, key = int(flat), []
        for size, names in zip(reversed(doc["size"]), reversed(codes)):
            key.append(names[flat % size])
            flat //= size
        key.reverse()
        years.setdefault(int(key[t]), {})[tuple(key[:t] + key[t + 1 :])] = value
    rest = dims[:t] + dims[t + 1 :]
    return {y: Cells(rest, years[y]) for y in sorted(years, reverse=True)}, url


def latest(dataset: str, params: dict, build: Callable[[Cells], dict]) -> tuple[dict, str]:
    """The table built from the newest year that has every required cell."""
    years, url = fetch(dataset, params)
    for year, cells in years.items():
        try:
            return {"reference_year": year, **build(cells)}, url
        except Missing:
            continue
    raise RuntimeError(f"{dataset} {params.get('geo')}: no complete year since {SINCE}")


def _age(a: int, b: int) -> str:
    return "Y_GE75" if a == 75 else f"Y{a}-{b}"


def age_sex(geo: str) -> tuple[dict, str]:
    def build(cells: Cells) -> dict:
        rows = [[a, b, *(cells.need(sex=s, age=f"Y{a}-{b}") for s in SEXES)] for a, b in BANDS + [(75, 79), (80, 84)]]
        rows.append([85, 95, *(cells.need(sex=s, age="Y_GE85") for s in SEXES)])
        return {"columns": ["age_from", "age_to", "female", "male"], "rows": rows}

    return latest("demo_pjangroup", {"geo": geo, "unit": "NR", "sex": list(SEXES)}, build)


def education(geo: str) -> tuple[dict, str]:
    def count(cells: Cells, a: int, b: int, s: str, e: str) -> float:
        if b == 74:  # no 70-74 group in the table: the 15-74 total minus the 5-year groups below
            return cells.need(sex=s, age="Y15-74", isced11=e) - sum(count(cells, x, y, s, e) for x, y in BANDS[:-1])
        return cells.get(sex=s, age=_age(a, b), isced11=e) or 0.0  # suppressed small cell

    def build(cells: Cells) -> dict:
        cells.need(sex="F", age="Y15-19", isced11="ED0-2")  # the year has data at all
        rows = [
            [a, b, SEXES[s], *(round(max(count(cells, a, b, s, e), 0.0), 1) for e in EDUCATION)]
            for a, b in BANDS for s in SEXES
        ]  # fmt: skip
        return {"unit": "thousand persons", "columns": ["age_from", "age_to", "sex", *EDUCATION.values()], "rows": rows}

    return latest("lfsa_pgaed", {"geo": geo, "unit": "THS_PER", "sex": list(SEXES), "isced11": list(EDUCATION)}, build)


def _by_age_sex(cells: Cells, dim: str, cats: dict[str, str], **fixed: str) -> list[list]:
    """Rows [age_from, age_to, sex, count per category]; suppressed small cells
    count as 0, but every row must have some data."""
    rows = []
    for a, b in BANDS + [(75, 95)]:
        for s in SEXES:
            counts = [cells.get(sex=s, age=_age(a, b), **{dim: c}, **fixed) for c in cats]
            if all(c is None for c in counts):
                raise Missing(f"{a}-{b} {s}")
            rows.append([a, b, SEXES[s], *(round(c or 0.0, 1) for c in counts)])
    return rows


def urbanisation(geo: str) -> tuple[dict, str]:
    if geo == "TR":
        return TR_URBANISATION, TR_URBANISATION["url"]

    def build(cells: Cells) -> dict:
        rows = _by_age_sex(cells, "deg_urb", DEGREES)
        return {"unit": "thousand persons", "columns": ["age_from", "age_to", "sex", *DEGREES.values()], "rows": rows}

    params = {"geo": geo, "unit": "THS_PER", "sex": list(SEXES), "deg_urb": list(DEGREES), "wstatus": "POP"}
    return latest("lfsa_pgauws", params, build)


def labour(geo: str) -> tuple[dict, str]:
    def build(cells: Cells) -> dict:
        rows = _by_age_sex(cells, "wstatus", LABOUR)
        return {"unit": "thousand persons", "columns": ["age_from", "age_to", "sex", *LABOUR.values()], "rows": rows}

    params = {"geo": geo, "unit": "THS_PER", "sex": list(SEXES), "citizen": "TOTAL", "wstatus": list(LABOUR)}
    return latest("lfsa_pganws", params, build)


TABLES = {
    "age_sex": ("demo_pjangroup", "Population on 1 January by 5-year age group and sex", age_sex),
    "education": ("lfsa_pgaed", "Population by educational attainment (ISCED 0-2 / 3-4 / 5-8), sex and age (LFS)", education),
    "urbanisation": ("lfsa_pgauws", "Population by degree of urbanisation (cities / towns and suburbs / rural areas), sex and age (LFS)", urbanisation),
    "labour": ("lfsa_pganws", "Population by labour status (employed / unemployed / inactive), sex and age (LFS)", labour),
}  # fmt: skip


def main() -> None:
    out = {
        "retrieved": date.today().isoformat(),
        "publisher": "Eurostat (figures for Türkiye supplied by TÜİK); Türkiye's urbanisation split from TÜİK directly",
        "licence": "Eurostat reuse policy, CC BY 4.0: https://ec.europa.eu/eurostat/about-us/policies/copyright",
        "notes": [
            "Education for 70-74 is the 15-74 total minus the 5-year groups 15-69; people 75+ use the 70-74 shares.",
            "Suppressed (unreliable) small cells in the LFS tables are stored as 0.",
            "Türkiye's urbanisation is TÜİK's national DEGURBA split; no age/sex breakdown is published.",
            "Türkiye's age/sex table is in tr_population.json.",
        ],
        "sources": {
            key: {"dataset": code, "label": label, "url": f"https://ec.europa.eu/eurostat/databrowser/view/{code}/default/table"}
            for key, (code, label, _) in TABLES.items()
        },
        "countries": {},
    }
    for geo in COUNTRIES:
        country = {}
        for key, (_, _, get) in TABLES.items():
            if key == "age_sex" and geo == "TR":
                continue
            table, url = get(geo)
            country[key] = {**table, "query": url}
            print(f"{geo} {key}: {table['reference_year']}", file=sys.stderr)
        out["countries"][geo] = country
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {OUT}", file=sys.stderr)


if __name__ == "__main__":
    main()
