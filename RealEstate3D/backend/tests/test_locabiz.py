import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db import seed
from app.db.session import get_db
from app.main import app
from app.models import PropertyFilter, PropertyType
from app.schemas.property import PropertyCreate
from app.services.property import PropertyService

SEARCH_URL = "/api/v1/locabiz/search"
RETAIL_QUERY = {
    "category": 0,
    "min": 40,
    "max": 80,
    "budget": 200_000,
    "area": "Центр",
    "profile": ["Средний", "от 15 кВт", "Желательно", "Да", "Отдельный канал"],
}
RETAIL_VALUES = {
    "district": "Центр",
    "area_m2": 40,
    "rent_month_rub": 200_000,
    "pedestrian_traffic_level": 2,
    "power_kw": 15,
    "display_windows": True,
    "first_line_entrance": True,
    "kitchen_exhaust": "separate",
}


@pytest.fixture
def catalog(postgres_sessions, monkeypatch):
    def database():
        with postgres_sessions() as db:
            yield db

    monkeypatch.setattr(seed, "SessionLocal", postgres_sessions)
    seed.seed_property_types()
    monkeypatch.setitem(app.dependency_overrides, get_db, database)

    def add(type_slug, name, values, availability="available"):
        with postgres_sessions() as db:
            type_id = db.scalar(
                select(PropertyType.id).where(PropertyType.slug == type_slug)
            )
            property_obj = PropertyService(db).create_property(
                PropertyCreate(
                    name=name,
                    address="Саратов",
                    property_type_id=type_id,
                    availability=availability,
                    filter_values=values,
                )
            )
            return property_obj.id

    with TestClient(app) as client:
        yield client, add


@pytest.mark.parametrize(
    "patch",
    [
        {"category": True},
        {"category": 4},
        {"min": "40"},
        {"min": 0},
        {"max": 39},
        {"budget": 2**53},
        {"area": "Кировский район"},
        {"profile": ["Средний"]},
        {"profile": ["Средний", "от 20 кВт", "Любые", "Да", "Любая"]},
        {"property_type_id": "retail"},
    ],
)
def test_search_rejects_invalid_payload(patch):
    with TestClient(app) as client:
        assert (
            client.post(SEARCH_URL, json={**RETAIL_QUERY, **patch}).status_code == 422
        )


def test_retail_search_filters_by_inclusive_bounds_and_ranks_both_types(catalog):
    client, add = catalog
    high_retail = add("retail", "Нижняя граница", RETAIL_VALUES)
    high_food = add("food-service", "Общепит", RETAIL_VALUES)
    no_windows = add(
        "food-service",
        "Верхняя граница",
        {
            **RETAIL_VALUES,
            "area_m2": 80,
            "pedestrian_traffic_level": 1,
            "display_windows": False,
        },
    )
    no_rent = add(
        "retail", "Неизвестная аренда", {**RETAIL_VALUES, "rent_month_rub": None}
    )
    no_availability = add("retail", "Требуется проверка", RETAIL_VALUES, "unknown")
    add("retail", "Сдано", RETAIL_VALUES, "unavailable")
    add("retail", "Высокая аренда", {**RETAIL_VALUES, "rent_month_rub": 200_001})
    add(
        "retail",
        "Вне площади сверху",
        {**RETAIL_VALUES, "area_m2": 81, "power_kw": None},
    )
    add("retail", "Вне площади снизу", {**RETAIL_VALUES, "area_m2": 39})
    add(
        "retail",
        "Слишком низкий трафик",
        {**RETAIL_VALUES, "pedestrian_traffic_level": 0},
    )
    add("retail", "Другой район", {**RETAIL_VALUES, "district": "Кировский"})

    response = client.post(SEARCH_URL, json=RETAIL_QUERY)
    assert response.status_code == 200, response.text
    result = response.json()
    assert [match["property"]["id"] for match in result["matches"]] == [
        *sorted([high_retail, high_food]),
        no_windows,
    ]
    assert [match["score"] for match in result["matches"]] == [100, 100, 95]
    rating = result["matches"][2]["rating"]
    assert rating["coverage"] == 100
    area = [factor for factor in rating["factors"] if factor["field"] == "area_m2"]
    assert len(area) == 1
    assert area[0]["weight"] == area[0]["earned"] == 20
    assert len(area[0]["checks"]) == 2
    assert [item["property"]["id"] for item in result["needs_verification"]] == [
        no_availability, no_rent,
    ]
    assert [item["score"] for item in result["needs_verification"]] == [100, 80]
    criteria = result["matches"][2]["criteria"]
    assert {
        (item["operator"], item["target"])
        for item in criteria
        if item["field"] == "area_m2"
    } == {
        ("gte", 40),
        ("lte", 80),
    }
    assert (
        next(item for item in criteria if item["field"] == "display_windows")["kind"]
        == "preference"
    )
    assert {
        (item["property"]["id"], item["needs_availability_check"])
        for item in result["needs_verification"]
    } == {(no_rent, False), (no_availability, True)}

    response = client.post(SEARCH_URL, json={**RETAIL_QUERY, "area": "Любой"})
    assert response.status_code == 200, response.text
    assert len(response.json()["matches"]) == 4


@pytest.mark.parametrize(
    ("category", "type_slug", "profile", "values", "invalid"),
    [
        (
            1,
            "office",
            ["B", "Кабинетная", "до 5 мин", "На территории"],
            {
                "office_class": "B",
                "office_layout": "cabinet",
                "minutes_to_stop": 5,
                "on_site_parking": True,
            },
            {"minutes_to_stop": 6},
        ),
        (
            2,
            "warehouse",
            ["от 2", "от 6 м", "Обязательно", "Холодильный"],
            {
                "truck_access_count": 2,
                "ceiling_height_m": 6,
                "loading_ramp": True,
                "temperature_mode": "refrigerated",
            },
            {"temperature_mode": "heated"},
        ),
        (
            3,
            "industrial",
            ["от 100 кВт", "Приточно-вытяжная", "от 5 м", "Да"],
            {
                "power_kw": 100,
                "ventilation": "supply_exhaust",
                "ceiling_height_m": 5,
                "truck_access": True,
            },
            {"truck_access": False},
        ),
    ],
)
def test_other_categories_require_their_typed_profile(
    catalog, category, type_slug, profile, values, invalid
):
    client, add = catalog
    values = {"area_m2": 50, "rent_month_rub": 100_000, **values}
    expected = add(type_slug, "Подходит", values)
    add(type_slug, "Есть нарушение", {**values, **invalid})
    response = client.post(
        SEARCH_URL,
        json={
            **RETAIL_QUERY,
            "category": category,
            "area": "Любой",
            "profile": profile,
        },
    )
    assert response.status_code == 200, response.text
    assert [item["property"]["id"] for item in response.json()["matches"]] == [expected]
    assert response.json()["needs_verification"] == []


def test_warehouse_legacy_boolean_does_not_invent_truck_access_count(catalog):
    client, add = catalog
    values = {"area_m2": 50, "rent_month_rub": 100_000, "ceiling_height_m": 6}
    add("warehouse", "Без подъезда", {**values, "truck_access": False})
    needs_count = add(
        "warehouse", "Количество неизвестно", {**values, "truck_access": True}
    )
    count_wins = add(
        "warehouse",
        "Количество указано",
        {**values, "truck_access": False, "truck_access_count": 2},
    )

    response = client.post(
        SEARCH_URL,
        json={
            **RETAIL_QUERY,
            "category": 2,
            "area": "Любой",
            "profile": ["от 2", "от 6 м", "Любой", "Любой"],
        },
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert [item["property"]["id"] for item in result["matches"]] == [count_wins]
    assert [item["property"]["id"] for item in result["needs_verification"]] == [
        needs_count
    ]
    uncertain = result["needs_verification"][0]
    assert "truck_access_count" not in uncertain["property"]["filter_values"]
    criterion = next(
        item for item in uncertain["criteria"] if item["field"] == "truck_access_count"
    )
    assert criterion["actual"] is None


def test_seed_adds_filters_to_an_existing_catalog(postgres_sessions, monkeypatch):
    with postgres_sessions.begin() as db:
        db.add(PropertyType(slug="office", id="preexisting", name="Existing offices"))
    monkeypatch.setattr(seed, "SessionLocal", postgres_sessions)
    seed.seed_property_types()
    seed.seed_property_types()

    with postgres_sessions() as db:
        filters = {
            slug: kind
            for slug, kind in db.execute(
                select(PropertyFilter.slug, PropertyFilter.filter_type).where(
                    PropertyFilter.property_type_id == "preexisting"
                )
            )
        }
    assert filters == {
        **{slug: kind for slug, _, kind in seed.STANDARD_FILTERS},
        "district": "text",
        "office_class": "text",
        "office_layout": "text",
        "minutes_to_stop": "number",
        "on_site_parking": "boolean",
    }


def test_seed_reports_conflicting_definitions_without_overwriting(
    postgres_sessions, monkeypatch, caplog
):
    with postgres_sessions.begin() as db:
        db.add(PropertyType(slug="office", id="preexisting", name="Existing offices"))
        db.flush()
        db.add_all(
            [
                PropertyFilter(
                    property_type_id="preexisting",
                    name="Older timing filter",
                    slug="minutes_to_stop",
                    filter_type="text",
                ),
                PropertyFilter(
                    property_type_id="preexisting",
                    name="Парковка на территории",
                    slug="existing_parking",
                    filter_type="boolean",
                ),
            ]
        )
    monkeypatch.setattr(seed, "SessionLocal", postgres_sessions)
    seed.seed_property_types()

    assert "Filter office/minutes_to_stop has type 'text'" in caplog.text
    assert "Filter office/on_site_parking was not seeded" in caplog.text
    with postgres_sessions() as db:
        filter_kind = db.scalar(
            select(PropertyFilter.filter_type).where(
                PropertyFilter.property_type_id == "preexisting",
                PropertyFilter.slug == "minutes_to_stop",
            )
        )
    assert filter_kind == "text"
