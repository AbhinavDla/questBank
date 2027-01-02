"""add templates shopping list and application checklist

Revision ID: c87d02bff1eb
Revises: f604069ecb23
Create Date: 2027-01-02 09:11:44.861064

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "c87d02bff1eb"
down_revision: str | Sequence[str] | None = "f604069ecb23"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Found by title on YouTube. Look at each one before you show it to anybody.
VIDEOS = {
    "Bench press": "3nMJyvfNBek",
    "Dumbbell bench press": "sTYWWaunX8o",
    "Incline dumbbell press": "5iACxPVXKGg",
    "Barbell row": "pNzp064j8g0",
    "Pull-up": "9yVGh3XbJ34",
    "Lat pulldown": "rpkWBC1gCcE",
    "Overhead press": "cGnhixvC8uA",
    "Lateral raise": "XPPfnSEATJA",
    "Barbell curl": "bJBUEpiZ4a8",
    "Triceps pushdown": "ylk5P1FqdLE",
    "Back squat": "_vNjV8teHW0",
    "Leg press": "P-FZknD_DxM",
    "Romanian deadlift": "Roe2hOnzXf4",
    "Plank": "mwlp75MS6Rg",
}


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "shopping_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("item", sa.Text(), nullable=False),
        sa.Column("bought", sa.Boolean(), server_default="false", nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_shopping_items_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_shopping_items")),
        sa.UniqueConstraint("user_id", "item", name=op.f("uq_shopping_items_user_id")),
    )
    op.create_table(
        "workout_templates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("muscles", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("exercise_ids", postgresql.ARRAY(sa.Uuid()), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_workout_templates_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_workout_templates")),
        sa.UniqueConstraint(
            "user_id", "name", name=op.f("uq_workout_templates_user_id")
        ),
    )
    op.add_column(
        "applications",
        sa.Column(
            "resume_tailored", sa.Boolean(), server_default="false", nullable=False
        ),
    )
    op.add_column(
        "applications",
        sa.Column(
            "referral_asked", sa.Boolean(), server_default="false", nullable=False
        ),
    )
    op.add_column("applications", sa.Column("follow_up_on", sa.Date(), nullable=True))
    exercises = sa.table(
        "exercises", sa.column("name"), sa.column("youtube_id"), sa.column("owner_id")
    )
    for name, video in VIDEOS.items():
        op.execute(
            exercises.update()
            .where(exercises.c.name == name, exercises.c.owner_id.is_(None))
            .values(youtube_id=video)
        )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("UPDATE exercises SET youtube_id = NULL WHERE owner_id IS NULL")
    op.drop_column("applications", "follow_up_on")
    op.drop_column("applications", "referral_asked")
    op.drop_column("applications", "resume_tailored")
    op.drop_table("workout_templates")
    op.drop_table("shopping_items")
