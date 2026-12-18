"""Refresh the enterprise counts in campaign/tr_business.json from Eurostat.

Not used at runtime: the app reads the committed JSON. Run it by hand when
Eurostat publishes a new year of business demography (bd_size):

    python scripts/fetch_tr_business.py [year]

It rewrites only the "enterprises" block. The "digital" block holds figures
from TÜİK's enterprise ICT survey bulletin, which has no open API, and is
edited by hand.
"""

from __future__ import annotations

import json
import sys
import urllib.request
from datetime import date
from pathlib import Path

TARGET = Path(__file__).resolve().parents[1] / "src/simulated_web_agent/campaign/tr_business.json"
API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/bd_size"
SIZES = {"0": "0", "1-4": "1-4", "5-9": "5-9", "GE10": "10+"}
TOTAL = "B-S_X_O_S94"  # business economy, the sum of the sections below
# NACE Rev. 2 sections in bd_size; S has no section total there, only S95 and S96.
SECTIONS = {
    "B": (["B"], "Madencilik ve taş ocakçılığı", "Mining and quarrying"),
    "C": (["C"], "İmalat", "Manufacturing"),
    "D": (["D"], "Elektrik, gaz, buhar ve iklimlendirme", "Electricity, gas, steam and air conditioning"),
    "E": (["E"], "Su temini, atık yönetimi ve iyileştirme", "Water supply, waste management and remediation"),
    "F": (["F"], "İnşaat", "Construction"),
    "G": (["G"], "Toptan ve perakende ticaret", "Wholesale and retail trade"),
    "H": (["H"], "Ulaştırma ve depolama", "Transportation and storage"),
    "I": (["I"], "Konaklama ve yiyecek hizmetleri", "Accommodation and food services"),
    "J": (["J"], "Bilgi ve iletişim", "Information and communication"),
    "K": (["K"], "Finans ve sigorta", "Finance and insurance"),
    "L": (["L"], "Gayrimenkul", "Real estate"),
    "M": (["M"], "Mesleki, bilimsel ve teknik faaliyetler", "Professional, scientific and technical activities"),
    "N": (["N"], "İdari ve destek hizmetleri", "Administrative and support services"),
    "P": (["P"], "Eğitim", "Education"),
    "Q": (["Q"], "İnsan sağlığı ve sosyal hizmetler", "Human health and social work"),
    "R": (["R"], "Kültür, sanat, eğlence ve spor", "Arts, entertainment and recreation"),
    "S": (["S95", "S96"], "Onarım ve kişisel hizmetler", "Repair and personal services"),
}


def fetch(year: str) -> dict:
    url = f"{API}?format=JSON&lang=EN&geo=TR&indic_sbs=ENT_NR&age=TOTAL&time={year}"
    with urllib.request.urlopen(url, timeout=120) as r:
        return {"url": url, **json.load(r)}


def cell(d: dict, nace: str, size: str) -> int:
    """One value from the JSON-stat cube; every other dimension has one category."""
    index = 0
    for name, n in zip(d["id"], d["size"]):
        cats = d["dimension"][name]["category"]["index"]
        key = {"nace_r2": nace, "sizeclas": size}.get(name, next(iter(cats)))
        index = index * n + cats[key]
    value = d["value"].get(str(index))
    if value is None:
        raise ValueError(f"no value for {nace} / {size}")
    return int(value)


def main(year: str = "2024") -> None:
    d = fetch(year)
    rows = [
        [code, tr, en, *(sum(cell(d, c, s) for c in codes) for s in SIZES)]
        for code, (codes, tr, en) in SECTIONS.items()
    ]
    total = cell(d, TOTAL, "TOTAL")
    if sum(sum(r[3:]) for r in rows) != total:
        print("warning: sections do not add up to the business-economy total", file=sys.stderr)
    out = json.loads(TARGET.read_text(encoding="utf-8")) if TARGET.exists() else {}
    out["enterprises"] = {
        "label": f"Eurostat bd_size {year} (TÜİK)",
        "source": "Eurostat, bd_size: Business demography by size class and NACE Rev. 2 activity, "
        "Türkiye, number of active enterprises (ENT_NR), all enterprise ages; compiled by TÜİK",
        "url": d["url"],
        "dataset_updated": d.get("updated", "")[:10],
        "retrieved": date.today().isoformat(),
        "reference_year": int(year),
        "size_classes": list(SIZES.values()),
        "size_note": "Number of employees: 0 = owner(s) only, no employees; bd_size does not split 10+ further.",
        "columns": ["section", "name_tr", "name_en", *SIZES.values()],
        "total": total,
        "rows": rows,
    }
    TARGET.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {len(rows)} sections, {total:,} enterprises ({year}) to {TARGET}")


if __name__ == "__main__":
    main(*sys.argv[1:2])
