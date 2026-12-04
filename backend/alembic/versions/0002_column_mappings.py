"""Add column_mappings table for saved Excel layout templates.

Revision ID: 0002_column_mappings
Revises: 0001_initial
Create Date: 2026-12-04 00:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_column_mappings"
down_revision: str | Sequence[str] | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "column_mappings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("layout_signature", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=True),
        sa.Column("sheet_name", sa.String(length=255), nullable=True),
        sa.Column("header_row_index", sa.Integer(), nullable=False),
        sa.Column(
            "mapping",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id",
            "layout_signature",
            name="uq_column_mappings_tenant_layout",
        ),
    )
    op.create_index(
        "ix_column_mappings_tenant_id",
        "column_mappings",
        ["tenant_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_column_mappings_tenant_id",
        table_name="column_mappings",
    )
    op.drop_table("column_mappings")
