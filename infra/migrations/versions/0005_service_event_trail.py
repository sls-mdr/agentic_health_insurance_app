"""service_event_log: correlation and causation for the Kafka trail

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-01
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("service_event_log", sa.Column("correlation_id", sa.Text(), nullable=True))
    op.add_column("service_event_log", sa.Column("causation_id", sa.Text(), nullable=True))
    op.create_index("ix_service_event_log_correlation_id", "service_event_log", ["correlation_id"])


def downgrade() -> None:
    op.drop_index("ix_service_event_log_correlation_id", table_name="service_event_log")
    op.drop_column("service_event_log", "causation_id")
    op.drop_column("service_event_log", "correlation_id")
