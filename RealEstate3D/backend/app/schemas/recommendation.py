from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.property import FilterValue, PropertySchema

CriterionStatus = Literal["met", "below_target", "above_target", "different", "unknown"]


class Requirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operator: Literal["eq", "gte", "lte"]
    value: FilterValue


class Preference(Requirement):
    weight: float = Field(default=1, gt=0, le=100, strict=True)


class RecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    property_type_id: str = Field(min_length=1, max_length=36)
    requirements: dict[str, Requirement] = Field(default_factory=dict, max_length=50)
    preferences: dict[str, Preference] = Field(default_factory=dict, max_length=50)
    limit: int = Field(default=20, ge=1, le=100)


class CriterionResult(BaseModel):
    field: str
    kind: Literal["requirement", "preference"]
    operator: Literal["eq", "gte", "lte"]
    target: FilterValue
    actual: FilterValue | None
    status: CriterionStatus
    weight: float | None = None
    points: float | None = None


class RatingFactor(BaseModel):
    field: str
    required: bool
    status: Literal["met", "partial", "unmet", "unknown"]
    weight: float
    earned: float
    checks: list[CriterionResult] = Field(default_factory=list)
    actual_minutes: float | None = None
    full_points_through_minutes: float | None = None
    distance_km: float | None = None


class QueryRating(BaseModel):
    version: str
    status: Literal["eligible", "needs_verification", "excluded"]
    coverage: float | None
    factors: list[RatingFactor]


class Recommendation(BaseModel):
    property: PropertySchema
    score: float | None
    criteria: list[CriterionResult]
    needs_availability_check: bool
    rating: QueryRating | None = Field(default=None, exclude_if=lambda value: value is None)


class RecommendationResponse(BaseModel):
    matches: list[Recommendation]
    needs_verification: list[Recommendation]
