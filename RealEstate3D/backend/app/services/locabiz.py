from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.locabiz import CATEGORIES
from app.repositories.property import PropertyRepository
from app.repositories.property_type import PropertyTypeRepository
from app.schemas.locabiz import LocabizSearchRequest
from app.schemas.property import FilterValue
from app.schemas.recommendation import Preference, RecommendationResponse, Requirement
from app.services.recommendation import rank_candidates

# The source is shared with ML in both the checkout and the API image.
rating_path = Path(__file__).resolve().parents[3] / "ml" / "src" / "locabiz_rating.py"
rating_spec = spec_from_file_location("locabiz_rating", rating_path)
if rating_spec is None or rating_spec.loader is None:
    raise ImportError(f"Unable to load LocaBiz rating from {rating_path}")
rating_module = module_from_spec(rating_spec)
rating_spec.loader.exec_module(rating_module)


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
        score_query=lambda criteria: rating_module.score_listing(
            category.type_slugs[0], [criterion.model_dump() for criterion in criteria]
        ),
        prepare_values=_warehouse_values
        if category.type_slugs == ("warehouse",)
        else None,
    )
