import logging

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.core.locabiz import CATEGORIES, DISTRICT_FILTER
from app.core.property_filters import FILTER_TYPE_ALIASES, STANDARD_FILTERS
from app.db.session import SessionLocal
from app.models import PropertyFilter, PropertyType

logger = logging.getLogger(__name__)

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
        property_types = list(
            db.scalars(
                select(PropertyType).where(
                    PropertyType.slug.in_([item["slug"] for item in PROPERTY_TYPES])
                )
            )
        )
        standard_slugs = {slug for slug, _, _ in STANDARD_FILTERS}
        locabiz_filters = {
            type_slug: [DISTRICT_FILTER]
            + [
                (field.slug, field.name, field.kind)
                for field in category.fields
                if field.slug not in standard_slugs
            ]
            for category in CATEGORIES
            for type_slug in category.type_slugs
        }
        filters = [
            {
                "property_type_id": property_type.id,
                "slug": slug,
                "name": name,
                "filter_type": filter_type,
            }
            for property_type in property_types
            for slug, name, filter_type in STANDARD_FILTERS
            + locabiz_filters.get(property_type.slug, [])
        ]
        if filters:
            db.execute(insert(PropertyFilter).values(filters).on_conflict_do_nothing())
            type_slugs = {
                property_type.id: property_type.slug for property_type in property_types
            }
            existing = {
                (type_id, slug): kind
                for type_id, slug, kind in db.execute(
                    select(
                        PropertyFilter.property_type_id,
                        PropertyFilter.slug,
                        PropertyFilter.filter_type,
                    ).where(PropertyFilter.property_type_id.in_(type_slugs))
                )
            }
            for entry in filters:
                type_id = entry["property_type_id"]
                slug = entry["slug"]
                actual = existing.get((type_id, slug))
                if actual is None:
                    logger.warning(
                        "Filter %s/%s was not seeded. Check for a filter already using the name %r.",
                        type_slugs[type_id],
                        slug,
                        entry["name"],
                    )
                elif FILTER_TYPE_ALIASES.get(actual) != entry["filter_type"]:
                    logger.warning(
                        "Filter %s/%s has type %r. The default is %r.",
                        type_slugs[type_id],
                        slug,
                        actual,
                        entry["filter_type"],
                    )

    print("Property types and standard filters seeded successfully!")


if __name__ == "__main__":
    seed_property_types()
