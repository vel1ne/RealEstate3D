import argparse
from pathlib import Path
from typing import Annotated, Literal
from uuid import NAMESPACE_URL, uuid5

from pydantic import AwareDatetime, BaseModel, Field, HttpUrl, StringConstraints
from sqlalchemy import select, text

from app.db.session import SessionLocal
from app.models import Property, PropertyType
from app.schemas.property import Availability, FilterValue, PropertyCreate
from app.services.property import InvalidPropertyFilterError, PropertyService

BUNDLED_BATCH = Path(__file__).with_name("data") / "commercial_rent_batch.json"
Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class RentalOffer(BaseModel):
    platform: Identifier
    external_id: Identifier
    osm_id: int = Field(strict=True, gt=-(2**53), lt=2**53)
    deal: Literal["rent"]
    property_type_slug: Identifier
    name: str
    address: str
    availability: Availability
    availability_checked_at: AwareDatetime | None = None
    source_url: HttpUrl
    filter_values: dict[str, FilterValue | None] = Field(max_length=99)


class RentalBatch(BaseModel):
    schema_version: Literal[1]
    items: list[RentalOffer] = Field(min_length=1)


def import_rental_batch(path: Path = BUNDLED_BATCH) -> tuple[int, int]:
    batch = RentalBatch.model_validate_json(path.read_bytes())
    offers = {}
    for offer in batch.items:
        # Length-prefix the platform so distinct pairs always have distinct keys.
        identity = f"{len(offer.platform)}:{offer.platform}:{offer.external_id}"
        property_id = str(uuid5(NAMESPACE_URL, f"realestate3d:rent:{identity}"))
        if property_id in offers:
            raise ValueError(f"Duplicate offer {offer.platform}/{offer.external_id}")
        offers[property_id] = offer

    with SessionLocal.begin() as db:
        db.execute(
            text(
                "SELECT pg_advisory_xact_lock(hashtext('realestate3d.commercial_rent'))"
            )
        )
        slugs = {offer.property_type_slug for offer in offers.values()}
        property_types = dict(
            db.execute(
                select(PropertyType.slug, PropertyType.id).where(
                    PropertyType.slug.in_(slugs)
                )
            ).all()
        )
        missing = slugs - property_types.keys()
        if missing:
            raise ValueError(
                f"Missing property types: {', '.join(sorted(missing))}. Run app.db.seed first."
            )

        existing = set(db.scalars(select(Property.id).where(Property.id.in_(offers))))
        service = PropertyService(db)
        for property_id, offer in offers.items():
            if property_id in existing:
                continue
            data = PropertyCreate(
                property_type_id=property_types[offer.property_type_slug],
                name=offer.name,
                address=offer.address,
                availability=offer.availability,
                availability_checked_at=offer.availability_checked_at,
                source_url=offer.source_url,
                filter_values={**offer.filter_values, "osm_id": offer.osm_id},
            )
            property_obj = service.repository.create(data)
            property_obj.id = property_id
            try:
                service.set_filter_values(property_obj, data.filter_values)
            except InvalidPropertyFilterError as exc:
                raise ValueError(
                    f"Offer {offer.platform}/{offer.external_id}: {exc}"
                ) from exc

    return len(offers) - len(existing), len(existing)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Import commercial rentals into the catalog"
    )
    parser.add_argument("path", type=Path, nargs="?", default=BUNDLED_BATCH)
    args = parser.parse_args()
    try:
        created, skipped = import_rental_batch(args.path)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Import failed: {exc}\n")
    print(f"Imported {created} offers, skipped {skipped} existing offers.")


if __name__ == "__main__":
    main()
