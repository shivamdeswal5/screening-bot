"""SQLAlchemy ORM model for saved Excel column mapping templates."""

import uuid

from sqlalchemy import Integer, String, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from resume_screening.infrastructure.db.base import Base, TenantTimestampMixin


class ColumnMappingModel(TenantTimestampMixin, Base):
    """Persists HR-confirmed Excel header mappings per layout signature."""

    __tablename__ = "column_mappings"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "layout_signature",
            name="uq_column_mappings_tenant_layout",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    layout_signature: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    sheet_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    header_row_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )
    mapping: Mapped[dict[str, str]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )
