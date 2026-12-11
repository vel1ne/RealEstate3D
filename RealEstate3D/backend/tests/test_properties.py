import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
from sqlalchemy import select

from app.core.config import settings
from app.db import seed
from app.db.session import get_db
from app.main import app
from app.models import PropertyFilter, PropertyType
from app.schemas.property import PropertyUpdate


@pytest.mark.parametrize("field", ["name", "address", "availability"])
def test_patch_rejects_null_for_a_non_nullable_property_field(field):
    assert PropertyUpdate().model_dump(exclude_unset=True) == {}
    with pytest.raises(ValidationError):
        PropertyUpdate.model_validate({field: None})


def test_catalog_writes_require_admin_credentials(monkeypatch):
    monkeypatch.setattr(settings, "admin_token", None)
    with TestClient(app) as client:
        assert client.post("/api/v1/properties/", json={}).status_code == 403
        monkeypatch.setattr(settings, "admin_token", SecretStr("test-admin-key"))
        response = client.post(
            "/api/v1/properties/", json={}, headers={"Authorization": "Bearer wrong"}
        )
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_catalog_and_recommendations_flow(postgres_sessions, monkeypatch):
    def database():
        with postgres_sessions() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, database)
    monkeypatch.setattr(settings, "admin_token", SecretStr("test-admin-key"))
    headers = {"Authorization": "Bearer test-admin-key"}

    with TestClient(app, headers=headers) as client:
        response = client.post(
            "/api/v1/admin/property-types/",
            json={"name": "Warehouse", "slug": "warehouse"},
        )
        assert response.status_code == 201, response.text
        type_id = response.json()["id"]
        response = client.post(
            "/api/v1/admin/property-filters/",
            json={
                "name": "Area",
                "slug": "area_m2",
                "property_type_id": type_id,
                "filter_type": "number",
            },
        )
        assert response.status_code == 201, response.text
        filter_id = response.json()["id"]
        response = client.post(
            "/api/v1/admin/property-filters/",
            json={
                "name": "Monthly rent",
                "slug": "rent_month_rub",
                "property_type_id": type_id,
                "filter_type": "number",
            },
        )
        assert response.status_code == 201, response.text
        response = client.post(
            "/api/v1/properties/",
            json={
                "name": "Invalid rent",
                "address": "Саратов",
                "property_type_id": type_id,
                "filter_values": {"rent_month_rub": -100},
            },
        )
        assert response.status_code == 422
        response = client.post(
            "/api/v1/properties/",
            json={
                "name": "Warehouse",
                "address": "Саратов",
                "property_type_id": type_id,
                "filter_values": {"area_m2": 400},
                "availability": "available",
                "availability_checked_at": "2026-12-10T12:00:00Z",
                "source_url": "https://example.org/catalog/1",
            },
        )
        assert response.status_code == 201, response.text
        property_id = response.json()["id"]
        assert client.get("/api/v1/properties/").json()[0]["filter_values"] == {
            "area_m2": 400
        }
        assert client.get(f"/api/v1/properties/{property_id}").json()["source_url"] == (
            "https://example.org/catalog/1"
        )

        query = {
            "property_type_id": type_id,
            "requirements": {"area_m2": {"operator": "gte", "value": 400}},
        }
        response = client.post("/api/v1/recommendations", json=query)
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["needs_verification"] == []
        assert result["matches"][0]["property"]["id"] == property_id
        assert result["matches"][0]["criteria"][0]["status"] == "met"

        response = client.patch(
            f"/api/v1/properties/{property_id}",
            json={"filter_values": {"rent_month_rub": -100}},
        )
        assert response.status_code == 422
        response = client.post(
            "/api/v1/recommendations",
            json={
                **query,
                "preferences": {"rent_month_rub": {"operator": "lte", "value": -100}},
            },
        )
        assert response.status_code == 422

        response = client.patch(
            f"/api/v1/properties/{property_id}",
            json={"name": "Should not persist", "filter_values": {"area_m2": True}},
        )
        assert response.status_code == 422
        response = client.patch(
            f"/api/v1/admin/property-filters/{filter_id}", json={"filter_type": "text"}
        )
        assert response.status_code == 409
        response = client.patch(
            f"/api/v1/properties/{property_id}",
            json={"filter_values": {"area_m2": None}},
        )
        assert response.status_code == 200, response.text
        assert response.json()["name"] == "Warehouse"
        result = client.post("/api/v1/recommendations", json=query).json()
        assert result["matches"] == []
        assert result["needs_verification"][0]["criteria"][0]["status"] == "unknown"

        wrong_target = {
            **query,
            "requirements": {"area_m2": {"operator": "eq", "value": "400"}},
        }
        assert (
            client.post("/api/v1/recommendations", json=wrong_target).status_code == 422
        )
        assert client.delete(f"/api/v1/properties/{property_id}").status_code == 204
        assert client.get(f"/api/v1/properties/{property_id}").status_code == 404


def test_seed_works_twice_without_duplicate_definitions(postgres_sessions, monkeypatch):
    monkeypatch.setattr(seed, "SessionLocal", postgres_sessions)
    seed.seed_property_types()
    seed.seed_property_types()
    with postgres_sessions() as db:
        type_slugs = list(db.scalars(select(PropertyType.slug)))
        filter_slugs = list(
            db.scalars(
                select(PropertyFilter.slug)
                .join(PropertyType)
                .where(PropertyType.slug == "free-purpose")
            )
        )

    assert sorted(type_slugs) == sorted(item["slug"] for item in seed.PROPERTY_TYPES)
    assert sorted(filter_slugs) == sorted(slug for slug, _, _ in seed.STANDARD_FILTERS)
