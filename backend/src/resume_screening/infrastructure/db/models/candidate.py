"""SQLAlchemy ORM model for candidates."""

import uuid

from sqlalchemy import ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from resume_screening.infrastructure.db.base import Base, TenantTimestampMixin


class CandidateModel(TenantTimestampMixin, Base):
    """Represents a candidate row imported for a specific job."""

    __tablename__ = "candidates"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    resume_url: Mapped[str] = mapped_column(Text, nullable=False)
    excel_row_number: Mapped[int] = mapped_column(Integer, nullable=False)
