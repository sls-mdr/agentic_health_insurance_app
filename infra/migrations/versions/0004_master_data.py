"""master data: gender entry, insurance status and change history

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-01
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("insured_person", sa.Column("gender_entry", sa.Text(), server_default="keine Angabe", nullable=False))
    op.add_column("insured_person", sa.Column("insurance_status", sa.Text(), server_default="pflichtversichert", nullable=False))
    op.create_table(
        "master_data_history",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("person_id", sa.Text(), nullable=False),
        sa.Column("field", sa.Text(), nullable=False),
        sa.Column("old_value", postgresql.JSONB(), nullable=False),
        sa.Column("new_value", postgresql.JSONB(), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("idempotency_key", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["person_id"], ["insured_person.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_master_data_history_person_id", "master_data_history", ["person_id"])


def downgrade() -> None:
    op.drop_index("ix_master_data_history_person_id", table_name="master_data_history")
    op.drop_table("master_data_history")
    op.drop_column("insured_person", "insurance_status")
    op.drop_column("insured_person", "gender_entry")
