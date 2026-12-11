from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StrictStr, model_validator

from app.core.locabiz import CATEGORIES

District = Literal[
    "Любой",
    "Центр",
    "Кировский",
    "Фрунзенский",
    "Ленинский",
    "Заводской",
    "Волжский",
    "Октябрьский",
]
SearchNumber = Annotated[int, Field(gt=0, le=2**53 - 1, strict=True)]


class LocabizSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: int = Field(ge=0, lt=len(CATEGORIES), strict=True)
    min: SearchNumber
    max: SearchNumber
    budget: SearchNumber
    area: District
    profile: list[StrictStr] = Field(max_length=5)

    @model_validator(mode="after")
    def validate_query(self) -> Self:
        if self.min > self.max:
            raise ValueError("Minimum area cannot exceed maximum area")

        fields = CATEGORIES[self.category].fields
        if len(self.profile) != len(fields):
            raise ValueError("Profile length does not match the category")

        for position, (field, choice) in enumerate(
            zip(fields, self.profile, strict=True)
        ):
            if choice not in field.options:
                raise ValueError(
                    f"Invalid profile option at index {position}: {field.slug}"
                )
        return self
