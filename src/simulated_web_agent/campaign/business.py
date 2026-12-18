"""Business customers: who the decision-makers in a B2B panel are.

For studies in Turkey, each business persona's sector (NACE section), size
class and role are drawn in code from the number of enterprises in
tr_business.json (Eurostat bd_size, compiled by TÜİK); the province follows
population shares, as an approximation, because no firm-by-province table
is stored. Elsewhere the model only gets spread hints for size and role.
"""

from __future__ import annotations

import json
import random
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import demographics
from .demographics import fold

DATA_FILE = Path(__file__).with_name("tr_business.json")
CUSTOMER_TYPES = ("individuals", "businesses", "both")

# Who in the firm the persona is, by size class. An assumption, not official
# data: in micro firms the owner decides, larger firms have buyers and users.
ROLE_WEIGHTS = {
    "0": {"owner": 1.0},
    "1-4": {"owner": 0.85, "operations": 0.15},
    "5-9": {"owner": 0.65, "operations": 0.25, "purchasing": 0.10},
    "10+": {"owner": 0.30, "purchasing": 0.35, "operations": 0.35},
    # size hints outside Turkey
    "1-9": {"owner": 0.80, "operations": 0.20},
    "10-49": {"owner": 0.40, "purchasing": 0.30, "operations": 0.30},
    "50+": {"owner": 0.10, "purchasing": 0.45, "operations": 0.45},
}
HINT_SIZES = ["1-9", "1-9", "10-49", "50+"]  # rough spread when there is no data

# Words (folded stems, matched at the start of a word) that name a NACE
# section, used for the optional sectors field and the audience text.
SECTOR_WORDS = {
    "B": ["madencilik", "maden ", "tas ocag", "mining", "quarry"],
    "C": ["imalat", "uretici", "uretim", "sanayi", "fabrika", "manufactur", "factory", "factories", "producer"],
    "D": ["enerji", "elektrik dagitim", "dogalgaz", "energy", "utilities"],
    "E": ["atik", "geri donusum", "waste", "recycling"],
    "F": ["insaat", "muteahhit", "construction", "contractor", "builder"],
    "G": [
        "ticaret", "e-ticaret", "eticaret", "perakende", "toptan", "magaza", "satici", "bayi",
        "retail", "wholesale", "e-commerce", "ecommerce", "online seller", "merchant", "shop", "store",
    ],  # fmt: skip
    # not "kargo" or "lojistik" alone: customers of a logistics service are described with them
    "H": ["lojistik firma", "lojistik sirket", "nakliyeci", "tasimacilik", "logistics compan", "transport compan", "freight forward", "haulier", "trucking"],
    "I": ["otel", "restoran", "lokanta", "kafe", "konaklama", "hotel", "restaurant", "cafe", "hospitality"],
    "J": ["yazilim", "bilisim", "telekom", "yayincilik", "software", "saas", "telecom", "publish"],
    "K": ["banka", "finans", "sigorta", "bank", "financ", "insur", "fintech"],
    "L": ["emlak", "gayrimenkul", "real estate"],
    "M": ["muhasebe", "mali musavir", "hukuk", "avukat", "danismanlik", "mimar", "muhendislik", "reklam", "ajans",
          "accounting", "accountant", "law firm", "lawyer", "consult", "architect", "engineering firm", "advertising", "agency", "agencies"],
    "N": ["kiralama", "temizlik sirket", "ozel guvenlik", "seyahat acente", "rental", "cleaning compan", "staffing", "travel agen"],
    "P": ["egitim kurum", "okul", "kurs", "dershane", "school", "education provider", "training provider"],
    "Q": ["saglik", "hastane", "klinik", "muayenehane", "health", "hospital", "clinic"],
    "R": ["spor salon", "eglence", "gym", "entertainment", "sports club"],
    "S": ["kuafor", "berber", "guzellik salon", "tamirci", "hairdress", "barber", "beauty salon", "repair shop"],
}  # fmt: skip


@lru_cache(maxsize=1)
def data() -> dict[str, Any]:
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


def sections() -> dict[str, tuple[str, str]]:
    """Section code -> (Turkish name, English name)."""
    return {code: (tr, en) for code, tr, en, *_ in data()["enterprises"]["rows"]}


def _word_match(alias: str, text: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(alias), text) is not None


def detect_sectors(text: str) -> list[str]:
    """Section codes named in free text, in A-Z order."""
    folded = fold(text) + " "
    return [code for code, words in SECTOR_WORDS.items() if any(_word_match(w, folded) for w in words)]


def match_sectors(names: list[str]) -> list[str]:
    """Section codes for a sectors field: a section letter, (part of) a section
    name in Turkish or English, or a known word. Raises ValueError naming any
    that match nothing."""
    names_by_code = {code: [fold(tr), fold(en)] for code, (tr, en) in sections().items()}
    out, unknown = [], []
    for name in names:
        key = fold(name).strip()
        if key.upper() in names_by_code:
            hits = [key.upper()]
        else:
            hits = [c for c, ns in names_by_code.items() if len(key) >= 4 and any(key in n for n in ns)]
            hits = hits or detect_sectors(name)
        if not hits:
            unknown.append(name)
        out += [h for h in hits if h not in out]
    if unknown:
        raise ValueError(f"unknown sector(s): {', '.join(unknown)}")
    return sorted(out)


def validate(obj) -> None:
    """Normalise customer_type and sectors on a Study or SiteTest."""
    obj.customer_type = (obj.customer_type or "individuals").strip().lower()
    if obj.customer_type not in CUSTOMER_TYPES:
        raise ValueError("customer_type must be 'individuals', 'businesses' or 'both'")
    sectors = obj.sectors.split(",") if isinstance(obj.sectors, str) else list(obj.sectors or [])
    obj.sectors = match_sectors([s for s in sectors if s and s.strip()])


def split(n: int, customer_type: str) -> tuple[int, int]:
    """(individuals, businesses) in a panel of n. "both" is half each; an odd
    extra slot goes to businesses, the side that usually pays in B2B2C."""
    if customer_type == "individuals":
        return n, 0
    if customer_type == "businesses":
        return 0, n
    return n // 2, n - n // 2


def resolve(study) -> dict[str, Any]:
    """Which businesses to draw: the sectors field wins, otherwise sectors named
    in the audience text, otherwise the whole business economy."""
    turkey = demographics.is_turkey(study.country)
    codes, from_audience = list(study.sectors), False
    if not codes:
        codes = detect_sectors(study.audience)
        from_audience = bool(codes)
    names = sections()
    spec: dict[str, Any] = {
        "official": turkey,
        "sectors": [[c, *names[c]] for c in codes],
        "from_audience": from_audience,
        "cities": list(study.cities) if turkey else [],
    }
    if turkey:
        d = data()
        spec["sources"] = [
            {"label": d["enterprises"]["label"], "reference_date": str(d["enterprises"]["reference_year"])},
            {"label": d["digital"]["label"], "reference_date": d["digital"]["published"]},
        ]
    return spec


def _roles(sizes: list[str], rng: random.Random) -> list[str]:
    """A role per slot, in each size class's ROLE_WEIGHTS shares."""
    roles = [""] * len(sizes)
    for size in dict.fromkeys(sizes):
        idx = [i for i, s in enumerate(sizes) if s == size]
        names = list(ROLE_WEIGHTS[size])
        picks = [names[k] for k in demographics._systematic(list(ROLE_WEIGHTS[size].values()), len(idx), rng)]
        rng.shuffle(picks)
        for i, role in zip(idx, picks):
            roles[i] = role
    return roles


def draw(n: int, spec: dict[str, Any], seed: int) -> list[dict[str, str]]:
    """n firms as {sector, size, city, role}, deterministic for a given seed.
    Sector and size follow the joint enterprise-count table; provinces follow
    population, independently; roles follow ROLE_WEIGHTS for the size."""
    if n <= 0:
        return []
    rng = random.Random(seed)
    table = data()["enterprises"]
    wanted = {c for c, *_ in spec["sectors"]}
    cells, weights = [], []
    for code, _, _, *counts in table["rows"]:
        if wanted and code not in wanted:
            continue
        for size, count in zip(table["size_classes"], counts):
            cells.append((code, size))
            weights.append(count)
    firms = [cells[i] for i in demographics._systematic(weights, n, rng)]
    rng.shuffle(firms)

    cities_wanted = set(spec["cities"])
    provinces = [(c, p) for c, p in demographics.data()["provinces"]["rows"] if not cities_wanted or c in cities_wanted]
    cities = [provinces[i][0] for i in demographics._systematic([p for _, p in provinces], n, rng)]
    rng.shuffle(cities)

    roles = _roles([size for _, size in firms], rng)
    return [
        {"sector": code, "size": size, "city": city, "role": role}
        for (code, size), city, role in zip(firms, cities, roles)
    ]


def hints(n: int, seed: int) -> list[dict[str, str]]:
    """Size and role hints when there is no business data for the country."""
    rng = random.Random(seed)
    sizes = [HINT_SIZES[i % len(HINT_SIZES)] for i in range(n)]
    rng.shuffle(sizes)
    return [{"size": s, "role": r} for s, r in zip(sizes, _roles(sizes, rng))]


def context() -> dict[str, Any]:
    """Official digital-adoption benchmarks by size, for the persona prompt."""
    d = data()["digital"]
    return {
        "official_ict_survey_pct_by_employees": {
            name: dict(zip(d["size_classes"], values)) for name, values in d["indicators_pct"].items()
        },
        "coverage": d["coverage"],
    }


def panel_spec(study) -> dict[str, Any] | None:
    """How the panel is built, for panel.json and the report: the consumer
    demographics (Turkey only), the customer type and split, and the business
    draw. None for a consumer panel outside Turkey, where nothing is drawn."""
    individuals, businesses = split(study.personas, study.customer_type)
    spec: dict[str, Any] = {}
    if individuals and demographics.is_turkey(study.country):
        spec = demographics.resolve(study)
    if businesses:
        spec["business"] = resolve(study)
    if not spec:
        return None
    return {"customer_type": study.customer_type, "split": {"individuals": individuals, "businesses": businesses}, **spec}
