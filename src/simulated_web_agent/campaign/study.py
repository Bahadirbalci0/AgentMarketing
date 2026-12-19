"""What a campaign study asks, as entered in the app."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Optional

from . import business, demographics, season
from .image import UPLOAD_ID

CHANNELS = [
    "instagram",
    "tiktok",
    "youtube",
    "x_twitter",
    "linkedin",
    "search_engine",
    "marketplace",
    "friends_family",
    "influencer",
    "email",
    "tv",
    "outdoor",
    "in_store",
    "other",
]


@dataclass
class Study:
    product_name: str
    product_description: str
    audience: str
    language: str = "tr"  # "tr" or "en": answers and report language
    category: str = ""
    country: str = "Türkiye"
    currency: str = "TRY"
    personas: int = 30
    customer_type: str = "individuals"  # individuals | businesses | both
    sectors: list[str] = field(default_factory=list)  # NACE sections, for businesses
    # optional panel filters; for Turkey, demographics are drawn from TÜİK data
    age_min: Optional[int] = None
    age_max: Optional[int] = None
    gender: str = "any"  # any | female | male
    cities: list[str] = field(default_factory=list)
    # modules
    ask_price: bool = True
    candidate_prices: list[float] = field(default_factory=list)
    ask_timing: bool = True  # busiest sales months, from official data (Turkey)
    shop: str = ""  # type of shop for those months, a key of tr_season.json
    ask_ideas: bool = False
    ideas: list[str] = field(default_factory=list)  # products or ideas to rank
    ask_concepts: bool = False
    concepts: list[str] = field(default_factory=list)
    ask_channels: bool = True
    custom_questions: list[str] = field(default_factory=list)
    image: Optional[str] = None  # upload id of an image the panel reacts to
    seed: int = 7

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Study":
        known = {f for f in cls.__dataclass_fields__}
        clean = {k: v for k, v in data.items() if k in known}
        study = cls(**clean)
        study.validate()
        return study

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def validate(self) -> None:
        if not self.product_name.strip() or not self.product_description.strip():
            raise ValueError("product_name and product_description are required")
        if not self.audience.strip():
            raise ValueError("audience is required")
        if self.language not in ("tr", "en"):
            raise ValueError("language must be 'tr' or 'en'")
        if not 1 <= int(self.personas) <= 500:
            raise ValueError("personas must be between 1 and 500")
        self.personas = int(self.personas)
        validate_panel_filters(self)
        self.candidate_prices = sorted(
            {float(p) for p in self.candidate_prices if float(p) > 0}
        )[:8]
        self.concepts = [c.strip() for c in self.concepts if c and c.strip()][:5]
        if self.ask_concepts and len(self.concepts) < 2:
            raise ValueError("concept testing needs at least two concepts")
        self.ideas = [i.strip() for i in self.ideas if i and i.strip()][:8]
        if self.ask_ideas and len(self.ideas) < 2:
            raise ValueError("comparing ideas needs at least two ideas")
        self.shop = self.shop or ""
        if self.shop and self.shop not in season.load()["shops"]:
            raise ValueError("unknown type of shop")
        self.custom_questions = [
            q.strip() for q in self.custom_questions if q and q.strip()
        ][:5]
        self.image = self.image or None
        if self.image is not None and not (
            isinstance(self.image, str) and UPLOAD_ID.fullmatch(self.image)
        ):
            raise ValueError("invalid image id")


def validate_panel_filters(obj) -> None:
    """Normalise and check age_min, age_max, gender, cities, customer_type and
    sectors on a Study or SiteTest."""
    lo_limit, hi_limit = demographics.AGE_LIMITS
    for name in ("age_min", "age_max"):
        value = getattr(obj, name)
        value = None if value in (None, "") else int(value)
        if value is not None and not lo_limit <= value <= hi_limit:
            raise ValueError(f"{name} must be between {lo_limit} and {hi_limit}")
        setattr(obj, name, value)
    if obj.age_min is not None and obj.age_max is not None and obj.age_min > obj.age_max:
        raise ValueError("age_min must not be greater than age_max")
    obj.gender = (obj.gender or "any").strip().lower()
    if obj.gender not in demographics.GENDERS:
        raise ValueError("gender must be 'any', 'female' or 'male'")
    cities = obj.cities.split(",") if isinstance(obj.cities, str) else list(obj.cities or [])
    cities = [c.strip() for c in cities if c and c.strip()]
    obj.cities = demographics.canonical_cities(cities) if demographics.is_turkey(obj.country) else cities
    business.validate(obj)
