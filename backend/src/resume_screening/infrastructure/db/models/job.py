"""SQLAlchemy ORM model for screening jobs."""

import uuid

from sqlalchemy import Integer, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from resume_screening.infrastructure.db.base import Base, TenantTimestampMixin


class JobModel(TenantTimestampMixin, Base):
    """Represents a job opening with configurable competency lists."""

    __tablename__ = "jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    must_have_competencies: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )
    nice_to_have_competencies: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )
    source_excel_key: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
    )
    source_sheet_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    source_header_row: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )
    source_filename: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
