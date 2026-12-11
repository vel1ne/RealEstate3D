import argparse
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from pydantic import TypeAdapter
from sqlalchemy import delete, insert, text

from app.db.session import SessionLocal
from app.models.site_data import SiteBuildingCard
from app.schemas.site_data import BuildingCard

CARDS = TypeAdapter(dict[str, BuildingCard])


def import_building_cards(path: Path) -> int:
    if path.suffix.lower() == ".zip":
        with ZipFile(path) as archive:
            payload = archive.read("frontend/building_cards.json")
    else:
        payload = path.read_bytes()

    cards = CARDS.validate_json(payload)
    if not cards:
        raise ValueError("Building snapshot is empty")

    rows = []
    offer_ids = set()
    for key, card in cards.items():
        if key != str(card.building.osm_id):
            raise ValueError(f"Building key differs from osm_id: {key}")
        for offer in card.offers:
            offer_id = (offer.platform, offer.external_id)
            if offer_id in offer_ids:
                raise ValueError(f"Duplicate offer: {offer_id!r}")
            if offer.deal != "rent" and offer.assessment.score is not None:
                raise ValueError(f"Assessment score on a non-rental offer: {offer_id!r}")
            offer_ids.add(offer_id)
        rows.append({"osm_id": card.building.osm_id, "card": card.model_dump(mode="json")})

    with SessionLocal.begin() as db:
        # Serialize full snapshot imports while existing cards remain readable.
        db.execute(text("LOCK TABLE site_building_cards IN SHARE ROW EXCLUSIVE MODE"))
        db.execute(delete(SiteBuildingCard))
        db.execute(insert(SiteBuildingCard), rows)

    return len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Import the historical site handoff cards")
    parser.add_argument("path", type=Path, help="Saratov handoff ZIP or building_cards.json")
    args = parser.parse_args()
    try:
        count = import_building_cards(args.path)
    except (BadZipFile, KeyError, OSError, ValueError) as exc:
        parser.exit(1, f"Import failed: {exc}\n")
    print(f"Imported {count} historical building cards")


if __name__ == "__main__":
    main()
