from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.core.property_filters import STANDARD_FILTERS
from app.db.session import SessionLocal
from app.models import PropertyFilter, PropertyType

PROPERTY_TYPES = [
    {
        "name": "Торговое помещение",
        "slug": "retail",
        "description": "Помещения для розничной торговли.",
    },
    {
        "name": "Офис",
        "slug": "office",
        "description": "Помещения для офисной деятельности.",
    },
    {
        "name": "Склад",
        "slug": "warehouse",
        "description": "Помещения для хранения товаров.",
    },
    {
        "name": "Общественное питание",
        "slug": "food-service",
        "description": "Помещения для кафе и ресторанов.",
    },
    {
        "name": "Производственное помещение",
        "slug": "industrial",
        "description": "Помещения для производственной деятельности.",
    },
    {
        "name": "Помещение свободного назначения",
        "slug": "free-purpose",
        "description": "Помещения для различных видов коммерческой деятельности.",
    },
]


def seed_property_types() -> None:
    with SessionLocal.begin() as db:
        db.execute(insert(PropertyType).values(PROPERTY_TYPES).on_conflict_do_nothing())
        type_ids = db.scalars(
            select(PropertyType.id).where(
                PropertyType.slug.in_([item["slug"] for item in PROPERTY_TYPES])
            )
        )
        filters = [
            {
                "property_type_id": property_type_id,
                "slug": slug,
                "name": name,
                "filter_type": filter_type,
            }
            for property_type_id in type_ids
            for slug, name, filter_type in STANDARD_FILTERS
        ]
        if filters:
            db.execute(insert(PropertyFilter).values(filters).on_conflict_do_nothing())

    print("Property types and standard filters seeded successfully!")


if __name__ == "__main__":
    seed_property_types()
