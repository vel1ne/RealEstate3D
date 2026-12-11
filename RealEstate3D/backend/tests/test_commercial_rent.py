import json

import pytest
from sqlalchemy import func, select

from app.db import commercial_rent, seed
from app.models import Property
from app.repositories.property import PropertyRepository


@pytest.fixture
def seeded_catalog(postgres_sessions, monkeypatch):
    monkeypatch.setattr(seed, "SessionLocal", postgres_sessions)
    monkeypatch.setattr(commercial_rent, "SessionLocal", postgres_sessions)
    seed.seed_property_types()
    return postgres_sessions


def test_rental_batch_import_preserves_existing_catalog_edits(seeded_catalog):
    batch = commercial_rent.RentalBatch.model_validate_json(
        commercial_rent.BUNDLED_BATCH.read_bytes()
    )
    assert commercial_rent.import_rental_batch() == (len(batch.items), 0)
    with seeded_catalog.begin() as db:
        properties = {p.source_url: p for p in PropertyRepository(db).get_all()}
        assert len(properties) == len(batch.items)
        for offer in batch.items:
            property_ = properties[str(offer.source_url)]
            assert property_.availability == "unknown"
            assert property_.availability_checked_at is None
            assert property_.attributes_by_slug["osm_id"] == offer.osm_id
            assert (
                property_.attributes_by_slug["rent_month_rub"]
                == offer.filter_values["rent_month_rub"]
            )
        edited = next(iter(properties.values()))
        property_id = edited.id
        edited.availability = "available"

    assert commercial_rent.import_rental_batch() == (0, len(batch.items))
    with seeded_catalog() as db:
        assert db.get(Property, property_id).availability == "available"


def test_invalid_offer_rolls_back_the_whole_batch(seeded_catalog, tmp_path):
    batch = json.loads(commercial_rent.BUNDLED_BATCH.read_bytes())
    batch["items"] = batch["items"][:2]
    batch["items"][1]["filter_values"]["undefined_filter"] = True
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(batch), encoding="utf-8")

    with pytest.raises(ValueError, match="undefined_filter"):
        commercial_rent.import_rental_batch(path)
    with seeded_catalog() as db:
        assert db.scalar(select(func.count()).select_from(Property)) == 0
