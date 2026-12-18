"""Panel demographics drawn from official Turkish population data.

For studies in Turkey, each persona's age, sex and province are drawn in
code from TÜİK figures (tr_population.json); the model only writes the
rest of the persona. Sampling is proportional to the national population,
which is an assumption, not the distribution of a product's customers.
"""

from __future__ import annotations

import json
import random
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA_FILE = Path(__file__).with_name("tr_population.json")
DEFAULT_AGES = (18, 70)
AGE_LIMITS = (15, 95)  # the age table starts at 15; 85+ is stored as 85-95
GENDERS = ("any", "female", "male")

ALIASES = {"urfa": "Şanlıurfa", "antep": "Gaziantep", "afyon": "Afyonkarahisar", "maras": "Kahramanmaraş", "icel": "Mersin"}
# Province names that are also ordinary words (intellectual, army, slap, ...):
# detected in free text only when capitalised.
AMBIGUOUS = {"aydin", "ordu", "tokat", "van", "batman", "mus"}
# Turkish suffixes written without an apostrophe ("İzmirde", "Ankaralı").
SUFFIXES = {
    "da", "de", "ta", "te", "daki", "deki", "taki", "teki", "dan", "den", "tan", "ten",
    "li", "lu", "liler", "lular", "lilar", "a", "e", "ya", "ye", "i", "u", "in", "un", "nin", "nun",
}  # fmt: skip
FEMALE_WORDS = {"women", "woman", "female", "females", "mother", "mothers", "moms", "mums"}
MALE_WORDS = {"men", "man", "male", "males", "father", "fathers", "dads"}
FEMALE_STEMS = ("kadin", "anne", "bayan", "babaanne")
MALE_STEMS = ("erkek", "baba")

_AGE_RANGE = [
    re.compile(r"\b(\d{2})\s*(?:-|–|—|to|ile|ila)\s*(\d{2})\s*(?:yas|years?|yrs?|y/o)"),
    re.compile(r"\b(?:aged?|ages|between)\s*(\d{2})\s*(?:-|–|—|to|and)\s*(\d{2})\b"),
]
_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")


def fold(text: str) -> str:
    """Lowercase ASCII form for matching: 'İstanbul'da' -> "istanbul'da"."""
    text = text.translate({ord("İ"): "i", ord("ı"): "i"})
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def is_turkey(country: str) -> bool:
    return fold(country or "").strip() in ("turkiye", "turkey", "tr")


@lru_cache(maxsize=1)
def data() -> dict[str, Any]:
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _province_index() -> dict[str, str]:
    index = {fold(name): name for name, _ in data()["provinces"]["rows"]}
    return {**index, **ALIASES}


def canonical_cities(names: list[str]) -> list[str]:
    """Official province names, in input order without duplicates; raises
    ValueError naming any that are not Turkish provinces."""
    index = _province_index()
    out, unknown = [], []
    for name in names:
        hit = index.get(fold(name).strip())
        if hit is None:
            unknown.append(name)
        elif hit not in out:
            out.append(hit)
    if unknown:
        raise ValueError(f"unknown province(s): {', '.join(unknown)}")
    return out


def detect_age(text: str) -> tuple[int, int] | None:
    folded = fold(text)
    for pattern in _AGE_RANGE:
        m = pattern.search(folded)
        if m:
            lo, hi = sorted((int(m.group(1)), int(m.group(2))))
            lo, hi = max(lo, AGE_LIMITS[0]), min(hi, AGE_LIMITS[1])
            if lo <= hi:
                return lo, hi
    return None


def detect_cities(text: str) -> list[str]:
    index = _province_index()
    found: list[str] = []
    for word in _WORD.findall(text):
        base = re.split("['’]", word)[0]
        key = fold(base)
        hit = index.get(key)
        if hit is None:  # suffix without apostrophe, long names only
            hit = next(
                (city for name, city in index.items() if len(name) >= 5 and key.startswith(name) and key[len(name):] in SUFFIXES),
                None,
            )  # fmt: skip
            name = fold(hit) if hit else ""
        else:
            name = key
        if hit and (name not in AMBIGUOUS or base[:1].isupper()) and hit not in found:
            found.append(hit)
    return found


def detect_gender(text: str) -> str:
    female = male = False
    for word in _WORD.findall(fold(text)):
        word = re.split("['’]", word)[0]
        if word in FEMALE_WORDS or word.startswith(FEMALE_STEMS):
            female = True
        elif word in MALE_WORDS or word.startswith(MALE_STEMS):
            male = True
    return "female" if female and not male else "male" if male and not female else "any"


def resolve(study) -> dict[str, Any]:
    """Who to draw: explicit study fields win, otherwise values detected in
    the audience text, otherwise all adults (18-70) in all of Turkey."""
    from_audience = []
    if study.age_min is None and study.age_max is None:
        detected = detect_age(study.audience)
        if detected:
            from_audience.append("age")
        lo, hi = detected or DEFAULT_AGES
    else:
        lo = study.age_min if study.age_min is not None else min(DEFAULT_AGES[0], study.age_max)
        hi = study.age_max if study.age_max is not None else max(DEFAULT_AGES[1], lo)
    gender = study.gender
    if gender == "any":
        gender = detect_gender(study.audience)
        if gender != "any":
            from_audience.append("gender")
    cities = list(study.cities)
    if not cities and is_turkey(study.country):
        cities = detect_cities(study.audience)
        if cities:
            from_audience.append("cities")
    d = data()
    sources = [
        {k: d[t][k] for k in ("label", "source", "url", "reference_date")} for t in ("age_sex", "provinces")
    ]
    return {"age_min": lo, "age_max": hi, "gender": gender, "cities": cities, "from_audience": from_audience, "sources": sources}


def _systematic(weights: list[float], n: int, rng: random.Random) -> list[int]:
    """n indexes proportional to weights. Each index gets its quota rounded
    down or up (systematic sampling with a seeded random start), so small
    panels still vary between seeds instead of always taking the largest groups."""
    step = sum(weights) / n
    point, cum, out = rng.random() * step, 0.0, []
    for i, w in enumerate(weights):
        cum += w
        while point < cum and len(out) < n:
            out.append(i)
            point += step
    out += [len(weights) - 1] * (n - len(out))  # float rounding at the very end
    return out


def draw(n: int, spec: dict[str, Any], seed: int, age_sex: list[list] | None = None) -> list[dict[str, Any]]:
    """n people as {age, gender, city}, deterministic for a given seed. Age and
    sex follow the joint age-sex table within [age_min, age_max]; provinces
    follow population, independently of age. ``age_sex`` rows of another
    country replace Turkey's table, and then no province is drawn."""
    if n <= 0:
        return []
    rng = random.Random(seed)
    lo, hi = spec["age_min"], spec["age_max"]
    sexes = ["female", "male"] if spec["gender"] == "any" else [spec["gender"]]
    cells, weights = [], []
    for a_from, a_to, female, male in age_sex or data()["age_sex"]["rows"]:
        a, b = max(lo, a_from), min(hi, a_to)
        if a > b:
            continue
        share = (b - a + 1) / (a_to - a_from + 1)
        for sex in sexes:
            cells.append((a, b, sex))
            weights.append((female if sex == "female" else male) * share)
    people = [cells[i] for i in _systematic(weights, n, rng)]
    people = [(rng.randint(a, b), sex) for a, b, sex in people]
    if age_sex is not None:
        rng.shuffle(people)
        return [{"age": age, "gender": sex} for age, sex in people]

    wanted = set(spec["cities"])
    provinces = [(c, p) for c, p in data()["provinces"]["rows"] if not wanted or c in wanted]
    cities = [provinces[i][0] for i in _systematic([p for _, p in provinces], n, rng)]

    rng.shuffle(people)
    rng.shuffle(cities)
    return [{"age": age, "gender": sex, "city": city} for (age, sex), city in zip(people, cities)]
