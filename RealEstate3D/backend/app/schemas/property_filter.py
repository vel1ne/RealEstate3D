from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.property_filters import FILTER_TYPE_ALIASES, FilterType


class PropertyFilterCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    slug: str = Field(min_length=1, max_length=100)
    filter_type: FilterType
    is_required: bool = False
    property_type_id: str

    @field_validator("filter_type", mode="before")
    @classmethod
    def normalize_filter_type(cls, value):
        return (
            FILTER_TYPE_ALIASES.get(value, value) if isinstance(value, str) else value
        )


class PropertyFilterUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    slug: str | None = Field(default=None, min_length=1, max_length=100)
    filter_type: FilterType | None = None
    is_required: bool | None = None

    @field_validator("name", "slug", "filter_type", "is_required", mode="before")
    @classmethod
    def validate_not_null(cls, value):
        if value is None:
            raise ValueError("Field cannot be null")
        return value

    @field_validator("filter_type", mode="before")
    @classmethod
    def normalize_filter_type(cls, value):
        return (
            FILTER_TYPE_ALIASES.get(value, value) if isinstance(value, str) else value
        )


class PropertyFilterSchema(BaseModel):
    id: str
    name: str
    slug: str
    filter_type: str
    is_required: bool
    property_type_id: str

    model_config = ConfigDict(from_attributes=True)
