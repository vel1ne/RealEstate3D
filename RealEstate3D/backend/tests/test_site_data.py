import json
import sqlite3
from contextlib import closing
from zipfile import ZipFile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routers import map_recommendations, site_data
from app.db import site_data as importer


def test_map_recommendations_use_profile_and_geojson_coordinates(tmp_path, monkeypatch):
    path = tmp_path / "warehouse_results.sqlite"
    monkeypatch.setattr(map_recommendations.settings, "warehouse_results_path", path)
    app = FastAPI()
    app.include_router(map_recommendations.router)
    client = TestClient(app)

    empty = client.get("/recommendations").json()
    assert empty["data_status"] == "not_loaded"
    assert empty["features"] == []
    assert not path.exists()

    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE wh_run (created_at TEXT);
            INSERT INTO wh_run VALUES ('2026-11-20');
            CREATE TABLE wh_building_score (
                osm_id INTEGER, lon REAL, lat REAL, address TEXT, name TEXT,
                building_type TEXT, total_universal REAL, total_transit REAL, total_city REAL
            );
            INSERT INTO wh_building_score VALUES
                (12, 46.06, 51.52, NULL, NULL, 'warehouse', 92.5, 12, 70),
                (-8000001234, 46.04, 51.53, NULL, NULL, 'warehouse', 0, 98, 80),
                (13, 46.06, 91, NULL, NULL, 'warehouse', 99, 99, 99);
        """)

    default = client.get("/recommendations").json()
    assert default["type"] == "FeatureCollection"
    assert default["generated_at"] == "2026-11-20"
    assert [feature["properties"]["score"] for feature in default["features"]] == [92.5, 0]
    transit = client.get("/recommendations?profile=transit&limit=1&min_score=98").json()
    feature, = transit["features"]
    assert feature["id"] == -8000001234
    assert feature["geometry"] == {"type": "Point", "coordinates": [46.04, 51.53]}
    assert client.get("/recommendations?profile=invalid").status_code == 422

    path.write_text("invalid SQLite file", encoding="utf-8")
    assert client.get("/recommendations").status_code == 503


def test_building_handoff_can_be_reimported_and_keeps_last_valid_snapshot(
    tmp_path, postgres_sessions, monkeypatch
):
    monkeypatch.setattr(importer, "SessionLocal", postgres_sessions)
    app = FastAPI()
    app.include_router(site_data.router, prefix="/api/v1")

    def get_db():
        with postgres_sessions() as db:
            yield db

    app.dependency_overrides[site_data.get_db] = get_db
    client = TestClient(app)

    osm_id = -8000001234
    offer = {
        "platform": "test", "external_id": "0001", "listing_status": "historical",
        "deal": "rent", "category": "warehouse", "price_period": "month",
        "description": "Not part of the public handoff contract",
        "assessment": {
            "version": "test", "status": "preliminary", "score": 0, "coverage": 75,
            "expert_review": {"verdict": "test", "comment": "Private note"},
        },
    }
    card = {
        "building": {"osm_id": osm_id, "floors": "2 (в том числе 1 подземный)"},
        "offers": [offer],
    }
    path = tmp_path / "handoff.zip"
    with ZipFile(path, "w") as archive:
        archive.writestr("frontend/building_cards.json", json.dumps({str(osm_id): card}))

    assert importer.import_building_cards(path) == 1
    assert importer.import_building_cards(path) == 1
    response = client.get(f"/api/v1/buildings/{osm_id}")
    assert response.status_code == 200
    assert response.json()["building"]["floors"] == "2 (в том числе 1 подземный)"
    imported, = response.json()["offers"]
    assert imported["external_id"] == "0001"
    assert imported["listing_status"] == "historical"
    assert imported["area_m2"] is None
    assert imported["assessment"]["score"] == 0
    assert "description" not in imported
    assert imported["assessment"]["expert_review"] == {"verdict": "test"}

    card["offers"].append(offer)
    broken = tmp_path / "building_cards.json"
    broken.write_text(json.dumps({str(osm_id): card}), encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate offer"):
        importer.import_building_cards(broken)
    assert client.get(f"/api/v1/buildings/{osm_id}").json() == response.json()
    assert client.get("/api/v1/buildings/100").status_code == 404
