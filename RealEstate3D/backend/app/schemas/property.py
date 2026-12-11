from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    StrictBool,
    StrictStr,
    field_validator,
)

Availability = Literal["available", "unavailable", "unknown"]
Number = Annotated[float, Field(strict=True, allow_inf_nan=False)]
FilterValue = StrictBool | Number | StrictStr


class PropertyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    address: str = Field(min_length=1, max_length=500)
    property_type_id: str
    availability: Availability = "unknown"
    source_url: HttpUrl | None = None
    availability_checked_at: AwareDatetime | None = None
    filter_values: dict[str, FilterValue | None] = Field(
        default_factory=dict, max_length=100
    )


class PropertyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    address: str | None = Field(default=None, min_length=1, max_length=500)
    availability: Availability | None = None
    source_url: HttpUrl | None = None
    availability_checked_at: AwareDatetime | None = None
    filter_values: dict[str, FilterValue | None] = Field(
        default_factory=dict, max_length=100
    )

    @field_validator("name", "address", "availability")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("Field cannot be null")
        return value


class PropertySchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str | None
    address: str
    property_type_id: str
    availability: Availability
    source_url: str | None
    availability_checked_at: datetime | None
    filter_values: dict[str, FilterValue] = Field(validation_alias="attributes_by_slug")
