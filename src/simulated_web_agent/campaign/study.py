"""What a campaign study asks, as entered in the app."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Optional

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
    # modules
    ask_price: bool = True
    candidate_prices: list[float] = field(default_factory=list)
    ask_timing: bool = True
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
        self.candidate_prices = sorted(
            {float(p) for p in self.candidate_prices if float(p) > 0}
        )[:8]
        self.concepts = [c.strip() for c in self.concepts if c and c.strip()][:5]
        if self.ask_concepts and len(self.concepts) < 2:
            raise ValueError("concept testing needs at least two concepts")
        self.custom_questions = [
            q.strip() for q in self.custom_questions if q and q.strip()
        ][:5]
        self.image = self.image or None
        if self.image is not None and not (
            isinstance(self.image, str) and UPLOAD_ID.fullmatch(self.image)
        ):
            raise ValueError("invalid image id")
