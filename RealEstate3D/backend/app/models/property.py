from datetime import datetime
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.property_filters import value_matches_filter
from app.db.base import Base

if TYPE_CHECKING:
    from app.models.property_filter_value import PropertyFilterValue
    from app.models.property_type import PropertyType


class Property(Base):
    __tablename__ = "properties"
    __table_args__ = (
        CheckConstraint(
            "availability IN ('available', 'unavailable', 'unknown')",
            name="ck_property_availability",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    address: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    property_type_id: Mapped[str] = mapped_column(
        ForeignKey("property_types.id"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    availability: Mapped[str] = mapped_column(
        String(16), server_default="unknown", nullable=False
    )
    source_url: Mapped[str | None] = mapped_column(String(2083))
    availability_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    property_type: Mapped["PropertyType"] = relationship(
        back_populates="properties",
    )
    filter_values: Mapped[list["PropertyFilterValue"]] = relationship(
        back_populates="property",
        cascade="all, delete-orphan",
    )

    @property
    def attributes_by_slug(self) -> dict[str, str | bool | int | float]:
        return {
            item.property_filter.slug: item.value
            for item in self.filter_values
            if item.property_filter.property_type_id == self.property_type_id
            and value_matches_filter(
                item.property_filter.filter_type,
                item.value,
                slug=item.property_filter.slug,
            )
        }
