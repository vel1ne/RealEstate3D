from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, FiniteFloat, StringConstraints

OSMId = Annotated[int, Field(ge=-(2**63), lt=2**63)]
Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Percentage = Annotated[FiniteFloat, Field(ge=0, le=100)]


class BuildingSnapshot(BaseModel):
    osm_id: OSMId
    address: str | None = None
    osm_address: str | None = None
    osm_type: str | None = None
    cadastral_number: str | None = None
    year_built: int | None = None
    year_opened: int | None = None
    floors: str | FiniteFloat | None = None
    footprint_m2: FiniteFloat | None = None
    area_m2: FiniteFloat | None = None


class Factor(BaseModel):
    name: str
    weight: Percentage
    value: Percentage | None = None
    detail: str = ""


class ExpertReview(BaseModel):
    verdict: str


class Assessment(BaseModel):
    version: str
    status: str
    score: Percentage | None = None
    coverage: Percentage | None = None
    factors: list[Factor] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    reason: str | None = None
    expert_review: ExpertReview | None = None


class HistoricalOffer(BaseModel):
    platform: Identifier
    external_id: Identifier
    deal: Literal["rent", "sale"]
    listing_status: Literal["historical"]
    category: str
    area_m2: FiniteFloat | None = None
    price_total_rub: FiniteFloat | None = None
    price_per_m2_rub: FiniteFloat | None = None
    price_period: str | None = None
    observed_on: date | None = None
    source_period: str | None = None
    assessment: Assessment


class BuildingCard(BaseModel):
    building: BuildingSnapshot
    offers: list[HistoricalOffer] = Field(min_length=1)
