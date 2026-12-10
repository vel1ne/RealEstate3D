from itertools import permutations

import pytest
from pydantic import ValidationError

from app.core.property_filters import value_matches_filter
from app.models import Property, PropertyFilter, PropertyFilterValue
from app.schemas.recommendation import RecommendationRequest
from app.services.recommendation import rank_properties

FILTER_TYPES = {
    "area_m2": "number",
    "rent_month_rub": "number",
    "power_kw": "number",
    "truck_access": "boolean",
}


def property_with(
    identifier: str, availability: str = "available", **values
) -> Property:
    property_obj = Property(
        id=identifier,
        name=identifier,
        address="Саратов",
        property_type_id="warehouse",
        availability=availability,
    )
    property_obj.filter_values = [
        PropertyFilterValue(
            property_filter=PropertyFilter(
                slug=name, property_type_id="warehouse", filter_type=FILTER_TYPES[name]
            ),
            value=value,
        )
        for name, value in values.items()
    ]
    return property_obj


def test_requirements_precede_ranking_and_unknown_is_separate():
    request = RecommendationRequest.model_validate(
        {
            "property_type_id": "warehouse",
            "requirements": {
                "area_m2": {"operator": "gte", "value": 400},
                "power_kw": {"operator": "gte", "value": 150},
            },
            "preferences": {
                "rent_month_rub": {"operator": "lte", "value": 100, "weight": 2},
                "truck_access": {"operator": "eq", "value": True},
            },
        }
    )
    by_rent = property_with(
        "by_rent", area_m2=400, power_kw=150, rent_month_rub=100, truck_access=True
    )
    by_access = property_with(
        "by_access", area_m2=420, power_kw=350, rent_month_rub=120, truck_access=True
    )
    unknown_preference = property_with(
        "unknown_preference", area_m2=420, power_kw=350, rent_month_rub=100
    )
    missing_power = property_with("missing_power", area_m2=400, truck_access=True)
    unknown_availability = property_with(
        "unknown_availability", "unknown", area_m2=400, power_kw=150
    )
    excluded = [
        property_with("too_small", area_m2=399),
        property_with("let", "unavailable", area_m2=450, power_kw=180),
    ]
    result = rank_properties(
        [
            missing_power,
            by_access,
            *excluded,
            unknown_availability,
            unknown_preference,
            by_rent,
        ],
        request,
    )

    assert [(item.property.id, item.score) for item in result.matches] == [
        ("by_rent", 100.0),
        ("by_access", 86.67),
        ("unknown_preference", 66.67),
    ]
    rent = result.matches[1].criteria[2]
    assert (rent.status, rent.actual, rent.target, rent.points, rent.weight) == (
        "above_target",
        120,
        100,
        80,
        2,
    )
    assert result.matches[2].criteria[3].status == "unknown"
    assert [item.property.id for item in result.needs_verification] == [
        "missing_power",
        "unknown_availability",
    ]
    missing_power, unconfirmed = result.needs_verification
    assert missing_power.criteria[1].status == "unknown"
    assert missing_power.score is None and not missing_power.needs_availability_check
    assert unconfirmed.needs_availability_check and unconfirmed.score is None


def test_legacy_incorrect_data_is_unknown_and_ties_are_stable():
    request = RecommendationRequest.model_validate(
        {
            "property_type_id": "warehouse",
            "requirements": {"area_m2": {"operator": "gte", "value": 1}},
            "limit": 1,
        }
    )
    properties = [
        property_with("a", area_m2=1),
        property_with("b", area_m2=2),
        property_with("c", area_m2="100"),
    ]
    for candidates in permutations(properties):
        result = rank_properties(list(candidates), request)
        assert [item.property.id for item in result.matches] == ["a"]
        assert result.matches[0].score is None
        assert result.needs_verification[0].criteria[0].actual is None


def test_legacy_negative_rent_does_not_confirm_a_budget_requirement():
    request = RecommendationRequest.model_validate(
        {
            "property_type_id": "warehouse",
            "requirements": {"rent_month_rub": {"operator": "lte", "value": 350_000}},
        }
    )
    result = rank_properties([property_with("legacy", rent_month_rub=-100)], request)
    assert result.matches == []
    assert result.needs_verification[0].criteria[0].status == "unknown"


@pytest.mark.parametrize(
    ("slug", "value", "valid"),
    [
        ("area_m2", 0, False),
        ("ceiling_height_m", 0, False),
        ("ceiling_height_m", 1, True),
        ("floor_load_t_m2", -1, False),
        ("power_kw", 0, True),
        ("rent_month_rub", 0, True),
        ("custom", -100, True),
    ],
)
def test_numeric_bounds_apply_only_to_standard_fields(slug, value, valid):
    assert value_matches_filter("number", value, slug=slug) is valid


@pytest.mark.parametrize("weight", [0, -1, float("nan"), float("inf"), True, "2"])
def test_invalid_weight_is_rejected(weight):
    with pytest.raises(ValidationError):
        RecommendationRequest.model_validate(
            {
                "property_type_id": "warehouse",
                "preferences": {
                    "truck_access": {"operator": "eq", "value": True, "weight": weight}
                },
            }
        )
