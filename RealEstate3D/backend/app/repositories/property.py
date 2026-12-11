from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.property import Property
from app.models.property_filter import PropertyFilter
from app.models.property_filter_value import PropertyFilterValue
from app.schemas.property import PropertyCreate, PropertyUpdate

_LOAD_FILTER_VALUES = selectinload(Property.filter_values).joinedload(
    PropertyFilterValue.property_filter
)


class PropertyRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_all(self) -> list[Property]:
        statement = (
            select(Property)
            .options(_LOAD_FILTER_VALUES)
            .order_by(Property.created_at.desc(), Property.id)
        )
        return list(self.db.scalars(statement).all())

    def get_by_id(
        self, property_id: str, *, for_update: bool = False
    ) -> Property | None:
        statement = (
            select(Property)
            .where(Property.id == property_id)
            .options(_LOAD_FILTER_VALUES)
        )
        if for_update:
            statement = statement.with_for_update()
        return self.db.scalar(statement)

    def get_recommendation_candidates(
        self, property_type_ids: list[str]
    ) -> list[Property]:
        statement = (
            select(Property)
            .options(_LOAD_FILTER_VALUES)
            .where(
                Property.property_type_id.in_(property_type_ids),
                Property.availability != "unavailable",
            )
        )
        return list(self.db.scalars(statement).all())

    def create(self, data: PropertyCreate) -> Property:
        properties = data.model_dump(exclude={"filter_values"})
        if data.source_url is not None:
            properties["source_url"] = str(data.source_url)
        property_obj = Property(**properties)
        self.db.add(property_obj)
        return property_obj

    def update(
        self,
        property_obj: Property,
        data: PropertyUpdate,
    ) -> Property:
        update_data = data.model_dump(exclude_unset=True, exclude={"filter_values"})
        if data.source_url is not None:
            update_data["source_url"] = str(data.source_url)
        if (
            data.availability is not None
            and data.availability != property_obj.availability
        ):
            update_data.setdefault("availability_checked_at", None)

        for field, value in update_data.items():
            setattr(property_obj, field, value)

        return property_obj

    def get_filters(
        self, property_type_id: str, *, lock: bool = False
    ) -> dict[str, PropertyFilter]:
        statement = (
            select(PropertyFilter)
            .where(PropertyFilter.property_type_id == property_type_id)
            .order_by(PropertyFilter.id)
        )
        if lock:
            statement = statement.with_for_update(read=True)
        return {item.slug: item for item in self.db.scalars(statement)}

    def delete(self, property_obj: Property) -> None:
        self.db.delete(property_obj)
        self.db.commit()
