"""Add source Excel storage metadata columns to jobs.

Revision ID: 0004_job_source_excel
Revises: 0003_batch_runs
Create Date: 2026-12-04 00:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_job_source_excel"
down_revision: str | Sequence[str] | None = "0003_batch_runs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "jobs",
        sa.Column("source_excel_key", sa.String(length=512), nullable=True),
    )
    op.add_column(
        "jobs",
        sa.Column("source_sheet_name", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "jobs",
        sa.Column("source_header_row", sa.Integer(), nullable=True),
    )
    op.add_column(
        "jobs",
        sa.Column("source_filename", sa.String(length=255), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("jobs", "source_filename")
    op.drop_column("jobs", "source_header_row")
    op.drop_column("jobs", "source_sheet_name")
    op.drop_column("jobs", "source_excel_key")
