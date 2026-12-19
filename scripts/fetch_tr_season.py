"""Build tr_season.json: in which months Turkish shops sell more than usual.

Source: Eurostat sts_trtu_m, unadjusted monthly sales volume by type of shop.
For each month: sales divided by the centred 12-month average around it, then
averaged over the years. 1.20 means 20% above an average month.

Free, no API key. Run from the repo root: python scripts/fetch_tr_season.py
"""

import datetime as dt
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from benchmarks.eurostat import API, decode_jsonstat  # noqa: E402

OUT = ROOT / "src" / "simulated_web_agent" / "campaign" / "tr_season.json"
SINCE = "2019-01"
SHOPS = {
    "G47": ("Genel perakende", "Retail in general"),
    "G47_FOOD": ("Gıda ve içecek", "Food and drink"),
    "G47_NF_CLTH": ("Giyim ve ayakkabı", "Clothing and shoes"),
    "G475": ("Ev eşyası ve mobilya", "Household goods and furniture"),
    "G474": ("Bilgisayar ve telefon", "Computers and phones"),
    "G476": ("Kitap, kırtasiye, spor ve oyuncak", "Books, stationery, sports and toys"),
    "G47_NF_HLTH": ("Eczane ve kozmetik", "Pharmacy and cosmetics"),
    "G4791": ("İnternetten satış", "Online shops"),
}


def seasonal_index(series: dict[str, float]) -> dict[int, float]:
    """{"2019-01": volume, ...} without gaps -> {1: index, ..., 12: index}."""
    times = sorted(series)
    first, last = (int(t[:4]) * 12 + int(t[-2:]) for t in (times[0], times[-1]))
    if last - first != len(times) - 1:
        raise ValueError("the monthly series has gaps")
    x = [series[t] for t in times]
    by_month = defaultdict(list)
    for i in range(6, len(x) - 6):
        average = (x[i - 6] / 2 + sum(x[i - 5 : i + 6]) + x[i + 6] / 2) / 12
        by_month[int(times[i][-2:])].append(x[i] / average)
    return {m: mean(by_month[m]) for m in range(1, 13)}


def main() -> None:
    shops = {}
    for code, (tr, en) in SHOPS.items():
        url = f"{API}/sts_trtu_m?geo=TR&unit=I21&s_adj=NSA&indic_bt=VOL_SLS&nace_r2={code}&sinceTimePeriod={SINCE}&format=JSON"
        with urlopen(url, timeout=60) as resp:
            series = {c["time"]: v for c, v, _ in decode_jsonstat(json.load(resp)) if v is not None}
        index = seasonal_index(series)
        shops[code] = {
            "tr": tr, "en": en, "from": min(series), "to": max(series),
            "index": [round(index[m], 3) for m in range(1, 13)],
        }  # fmt: skip
    data = {
        "source": "Eurostat sts_trtu_m (CC BY 4.0)",
        "measure": "unadjusted sales volume relative to the centred 12-month average, mean over the years",
        "retrieved": dt.date.today().isoformat(),
        "shops": shops,
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for code, s in shops.items():
        print(code, s["from"], s["to"], s["index"])


if __name__ == "__main__":
    main()
