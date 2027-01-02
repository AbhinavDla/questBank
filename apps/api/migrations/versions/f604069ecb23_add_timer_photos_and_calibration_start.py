"""add timer photos and calibration start

Revision ID: f604069ecb23
Revises: 379fc702c48d
Create Date: 2027-01-02 09:08:11.826870

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "f604069ecb23"
down_revision: str | Sequence[str] | None = "379fc702c48d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("calibrations", sa.Column("active_from", sa.DateTime(timezone=True)))
    op.execute("UPDATE calibrations SET active_from = created_at")
    op.alter_column("calibrations", "active_from", nullable=False)
    # A timer that runs during the deploy starts again. That's an hour at most.
    op.execute("DELETE FROM timer_runs")
    op.add_column(
        "timer_runs", sa.Column("seen_at", sa.DateTime(timezone=True), nullable=False)
    )
    op.add_column(
        "timer_runs", sa.Column("counted_seconds", sa.Integer(), nullable=False)
    )
    op.add_column(
        "timer_runs",
        sa.Column(
            "photo_moments", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
    )
    op.add_column("timer_runs", sa.Column("photos_taken", sa.Integer(), nullable=False))
    op.add_column(
        "timer_runs",
        sa.Column("photo_due_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.drop_column("timer_runs", "started_at")


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DELETE FROM timer_runs")
    op.add_column(
        "timer_runs",
        sa.Column(
            "started_at",
            postgresql.TIMESTAMP(timezone=True),
            autoincrement=False,
            nullable=False,
        ),
    )
    op.drop_column("timer_runs", "photo_due_at")
    op.drop_column("timer_runs", "photos_taken")
    op.drop_column("timer_runs", "photo_moments")
    op.drop_column("timer_runs", "counted_seconds")
    op.drop_column("timer_runs", "seen_at")
    op.drop_column("calibrations", "active_from")
