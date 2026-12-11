from sqlalchemy.orm import Session

from app.core.locabiz import CATEGORIES
from app.repositories.property import PropertyRepository
from app.repositories.property_type import PropertyTypeRepository
from app.schemas.locabiz import LocabizSearchRequest
from app.schemas.property import FilterValue
from app.schemas.recommendation import Preference, RecommendationResponse, Requirement
from app.services.recommendation import rank_candidates


def _warehouse_values(values: dict[str, FilterValue]) -> dict[str, FilterValue]:
    if "truck_access_count" not in values and values.get("truck_access") is False:
        return {**values, "truck_access_count": 0.0}
    return values


def search_locabiz(
    db: Session, request: LocabizSearchRequest
) -> RecommendationResponse:
    category = CATEGORIES[request.category]
    requirements = [
        ("area_m2", Requirement(operator="gte", value=request.min)),
        ("area_m2", Requirement(operator="lte", value=request.max)),
        ("rent_month_rub", Requirement(operator="lte", value=request.budget)),
    ]
    if request.area != "Любой":
        requirements.append(
            ("district", Requirement(operator="eq", value=request.area))
        )

    preferences: dict[str, Preference] = {}
    for field, choice in zip(category.fields, request.profile, strict=True):
        rule = field.options[choice]
        if rule is None:
            continue
        operator, value = rule
        if operator == "prefer":
            preferences[field.slug] = Preference(operator="eq", value=value)
        else:
            requirements.append(
                (field.slug, Requirement(operator=operator, value=value))
            )

    type_ids = PropertyTypeRepository(db).get_ids_by_slugs(category.type_slugs)
    properties = PropertyRepository(db).get_recommendation_candidates(type_ids)
    return rank_candidates(
        properties,
        requirements,
        preferences,
        limit=20,
        prepare_values=_warehouse_values
        if category.type_slugs == ("warehouse",)
        else None,
    )
