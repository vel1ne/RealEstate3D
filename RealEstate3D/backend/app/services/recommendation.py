from sqlalchemy.orm import Session

from app.core.property_filters import value_matches_filter
from app.models.property import Property
from app.repositories.property import PropertyRepository
from app.repositories.property_type import PropertyTypeRepository
from app.schemas.property import FilterValue, PropertySchema
from app.schemas.recommendation import (
    CriterionResult,
    CriterionStatus,
    Preference,
    Recommendation,
    RecommendationRequest,
    RecommendationResponse,
    Requirement,
)
from app.services.property import InvalidPropertyFilterError
from app.services.property_type import PropertyTypeNotFoundError


def _evaluate(
    field: str, criterion: Requirement, actual: FilterValue | None
) -> CriterionResult:
    target = criterion.value
    operator = criterion.operator
    status: CriterionStatus = "met"
    if actual is None or type(actual) is not type(target):
        status = "unknown"
        actual = None
    elif operator == "gte" and actual < target:
        status = "below_target"
    elif operator == "lte" and actual > target:
        status = "above_target"
    elif operator == "eq" and actual != target:
        status = "different"

    result = CriterionResult(
        field=field,
        kind="requirement",
        operator=operator,
        target=target,
        actual=actual,
        status=status,
    )
    if isinstance(criterion, Preference):
        result.kind = "preference"
        result.weight = criterion.weight
        if status == "met":
            result.points = 100.0
        elif (
            status in ("above_target", "below_target")
            and isinstance(actual, float)
            and isinstance(target, float)
        ):
            result.points = (
                max(0.0, 1 - abs(actual - target) / (abs(target) or 1.0)) * 100
            )
        else:
            result.points = 0.0
    return result


def rank_properties(
    properties: list[Property], request: RecommendationRequest
) -> RecommendationResponse:
    matches = []
    needs_verification = []
    for property_obj in properties:
        if property_obj.availability == "unavailable":
            continue
        property_data = PropertySchema.model_validate(property_obj)
        values = property_data.filter_values
        requirements = [
            _evaluate(field, criterion, values.get(field))
            for field, criterion in request.requirements.items()
        ]
        if any(result.status not in ("met", "unknown") for result in requirements):
            continue

        preferences = [
            _evaluate(field, criterion, values.get(field))
            for field, criterion in request.preferences.items()
        ]
        needs_availability_check = property_obj.availability != "available"
        verification_required = needs_availability_check or any(
            result.status == "unknown" for result in requirements
        )
        score = None
        if preferences and not verification_required:
            total = sum(
                (result.points or 0) * (result.weight or 0) for result in preferences
            )
            weight = sum(criterion.weight for criterion in request.preferences.values())
            score = round(total / weight, 2)

        result = Recommendation(
            property=property_data,
            score=score,
            criteria=requirements + preferences,
            needs_availability_check=needs_availability_check,
        )
        if verification_required:
            needs_verification.append(result)
        else:
            matches.append(result)

    matches.sort(key=lambda result: (-(result.score or 0), result.property.id))
    needs_verification.sort(key=lambda result: result.property.id)
    return RecommendationResponse(
        matches=matches[: request.limit],
        needs_verification=needs_verification[: request.limit],
    )


class RecommendationService:
    def __init__(self, db: Session) -> None:
        self.properties = PropertyRepository(db)
        self.types = PropertyTypeRepository(db)

    def recommend(self, request: RecommendationRequest) -> RecommendationResponse:
        if self.types.get_by_id(request.property_type_id) is None:
            raise PropertyTypeNotFoundError("Property type not found")

        filters = self.properties.get_filters(request.property_type_id)
        criteria = [*request.requirements.items(), *request.preferences.items()]
        for field, criterion in criteria:
            definition = filters.get(field)
            if definition is None:
                raise InvalidPropertyFilterError(f"Unknown filter: {field}")
            if not value_matches_filter(
                definition.filter_type, criterion.value, slug=field
            ):
                raise InvalidPropertyFilterError(
                    f"Incorrect target value for filter: {field}"
                )
            if criterion.operator != "eq" and not value_matches_filter(
                "number", criterion.value
            ):
                raise InvalidPropertyFilterError(
                    f"Only numeric filters support gte/lte: {field}"
                )

        properties = self.properties.get_recommendation_candidates(
            request.property_type_id
        )
        return rank_properties(properties, request)
