from sqlalchemy.orm import Session

from app.core.property_filters import value_matches_filter
from app.models.property import Property
from app.models.property_filter_value import PropertyFilterValue
from app.repositories.property import PropertyRepository
from app.repositories.property_type import PropertyTypeRepository
from app.schemas.property import FilterValue, PropertyCreate, PropertyUpdate
from app.services.property_type import PropertyTypeNotFoundError


class PropertyNotFoundError(Exception):
    pass


class InvalidPropertyFilterError(Exception):
    pass


class PropertyService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = PropertyRepository(db)
        self.type_repository = PropertyTypeRepository(db)

    def get_all_properties(self) -> list[Property]:
        return self.repository.get_all()

    def get_property(self, property_id: str, *, for_update: bool = False) -> Property:
        property_obj = self.repository.get_by_id(property_id, for_update=for_update)

        if property_obj is None:
            raise PropertyNotFoundError(
                f"Объект недвижимости с ID {property_id} не найден"
            )

        return property_obj

    def create_property(self, data: PropertyCreate) -> Property:
        if self.type_repository.get_by_id(data.property_type_id, for_read=True) is None:
            raise PropertyTypeNotFoundError("Property type not found")

        property_obj = self.repository.create(data)
        self.set_filter_values(property_obj, data.filter_values)
        self.db.commit()
        return property_obj

    def update_property(
        self,
        property_id: str,
        data: PropertyUpdate,
    ) -> Property:
        property_obj = self.get_property(property_id, for_update=True)
        self.set_filter_values(property_obj, data.filter_values)
        self.repository.update(property_obj, data)
        self.db.commit()
        return property_obj

    def delete_property(self, property_id: str) -> None:
        property_obj = self.get_property(property_id, for_update=True)
        self.repository.delete(property_obj)

    def set_filter_values(
        self, property_obj: Property, values: dict[str, FilterValue | None]
    ) -> None:
        if not values:
            return
        filters = self.repository.get_filters(property_obj.property_type_id, lock=True)
        existing = {
            item.property_filter_id: item for item in property_obj.filter_values
        }
        for slug, value in values.items():
            property_filter = filters.get(slug)
            if property_filter is None:
                raise InvalidPropertyFilterError(f"Unknown filter: {slug}")
            current = existing.get(property_filter.id)
            if value is None:
                if current is not None:
                    property_obj.filter_values.remove(current)
                continue
            if not value_matches_filter(property_filter.filter_type, value, slug=slug):
                raise InvalidPropertyFilterError(f"Incorrect value for filter: {slug}")
            if current is not None:
                current.value = value
            else:
                property_obj.filter_values.append(
                    PropertyFilterValue(property_filter=property_filter, value=value)
                )
