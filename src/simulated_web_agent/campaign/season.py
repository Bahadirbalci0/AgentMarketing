"""Busiest sales months from official data (tr_season.json), not from personas.

Asked for the best month, the panel said September for almost everything. The
data covers Turkey only; scripts/fetch_tr_season.py refreshes it.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from . import demographics

DATA_FILE = Path(__file__).with_name("tr_season.json")
DEFAULT_SHOP = "G47"


@lru_cache(maxsize=1)
def load() -> dict[str, Any]:
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


def season(country: str, shop: str = "") -> Optional[dict[str, Any]]:
    """Sales by month (1.2 = 20% above average) for a type of shop, or None
    outside Turkey, where the app has no data."""
    if not demographics.is_turkey(country):
        return None
    data = load()
    s = data["shops"][shop or DEFAULT_SHOP]
    months = dict(enumerate(s["index"], 1))
    return {
        "shop": {"tr": s["tr"], "en": s["en"]},
        "months": months,
        "top": sorted(months, key=lambda m: -months[m])[:3],
        "source": data["source"],
        "period": [s["from"], s["to"]],
    }
