"""create gym tables

Revision ID: 8a0db84fa752
Revises: a0fc77d32afe
Create Date: 2027-01-01 05:33:32.071023

"""

from collections.abc import Sequence
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "8a0db84fa752"
down_revision: str | Sequence[str] | None = "a0fc77d32afe"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Muscle, rank (1 is the main lift), equipment, name, cues. Written for QuestBank.
CATALOGUE: list[tuple[str, int, str, str, list[str]]] = [
    (
        "chest",
        1,
        "barbell",
        "Bench press",
        [
            "Feet flat, shoulder blades pulled together",
            "Bar to the middle of the chest",
            "Elbows at about 45 degrees",
        ],
    ),
    (
        "chest",
        2,
        "dumbbells",
        "Dumbbell bench press",
        [
            "Wrists above the elbows",
            "Lower until you feel a stretch",
            "Press up and slightly together",
        ],
    ),
    (
        "chest",
        3,
        "dumbbells",
        "Incline dumbbell press",
        [
            "Bench at about 30 degrees",
            "Lower to the upper chest",
            "Don't bounce at the bottom",
        ],
    ),
    (
        "chest",
        4,
        "machines",
        "Chest press machine",
        [
            "Handles level with the middle of the chest",
            "Shoulders stay on the pad",
            "Slow on the way back",
        ],
    ),
    (
        "chest",
        5,
        "cables",
        "Cable fly",
        [
            "A small bend in the elbows that doesn't change",
            "Bring the hands together in an arc",
            "Stop before the shoulders roll forward",
        ],
    ),
    (
        "chest",
        6,
        "bodyweight",
        "Push-up",
        [
            "Body in one straight line",
            "Hands just wider than the shoulders",
            "Chest nearly to the floor",
        ],
    ),
    (
        "back",
        1,
        "barbell",
        "Barbell row",
        ["Flat back, hips pushed back", "Pull to the belly button", "Don't swing"],
    ),
    (
        "back",
        2,
        "bodyweight",
        "Pull-up",
        [
            "Start from straight arms",
            "Pull the elbows to the ribs",
            "Chin over the bar",
        ],
    ),
    (
        "back",
        3,
        "machines",
        "Lat pulldown",
        ["Lean back only a little", "Bar to the upper chest", "Let it up slowly"],
    ),
    (
        "back",
        4,
        "dumbbells",
        "One-arm dumbbell row",
        [
            "One hand and knee on the bench",
            "Pull towards the hip",
            "Keep the back flat",
        ],
    ),
    (
        "back",
        5,
        "cables",
        "Seated cable row",
        ["Sit tall", "Pull to the belly", "Shoulder blades together at the end"],
    ),
    (
        "back",
        6,
        "cables",
        "Face pull",
        ["Rope to the forehead", "Elbows high", "Thumbs point back at the end"],
    ),
    (
        "shoulders",
        1,
        "barbell",
        "Overhead press",
        [
            "Squeeze glutes and belly",
            "Bar close to the face",
            "Head through at the top",
        ],
    ),
    (
        "shoulders",
        2,
        "dumbbells",
        "Seated dumbbell press",
        [
            "Back against the pad",
            "Lower to ear height",
            "Don't bang the weights together",
        ],
    ),
    (
        "shoulders",
        3,
        "machines",
        "Shoulder press machine",
        [
            "Seat so the handles start at ear height",
            "Don't shrug",
            "Slow on the way down",
        ],
    ),
    (
        "shoulders",
        4,
        "dumbbells",
        "Lateral raise",
        ["A small bend in the elbows", "Up to shoulder height", "Lead with the elbows"],
    ),
    (
        "shoulders",
        5,
        "cables",
        "Cable lateral raise",
        ["Stand side-on to the cable", "No swinging", "Two seconds down"],
    ),
    (
        "shoulders",
        6,
        "bodyweight",
        "Pike push-up",
        [
            "Hips high",
            "Head towards the floor in front of the hands",
            "Elbows point back",
        ],
    ),
    (
        "arms",
        1,
        "barbell",
        "Barbell curl",
        ["Elbows stay at your sides", "No swinging", "All the way down"],
    ),
    (
        "arms",
        2,
        "cables",
        "Triceps pushdown",
        ["Elbows pinned to your sides", "Straighten fully", "Let it up slowly"],
    ),
    (
        "arms",
        3,
        "dumbbells",
        "Dumbbell curl",
        ["Turn the palms up as you lift", "Elbows stay still", "All the way down"],
    ),
    (
        "arms",
        4,
        "dumbbells",
        "Overhead triceps extension",
        ["Elbows point forward", "Lower behind the head", "Keep the ribs down"],
    ),
    (
        "arms",
        5,
        "dumbbells",
        "Hammer curl",
        ["Palms face each other", "Wrists straight", "No swinging"],
    ),
    (
        "arms",
        6,
        "machines",
        "Triceps dip machine",
        ["Shoulders down", "Elbows back, not out", "Straighten fully"],
    ),
    (
        "arms",
        7,
        "bodyweight",
        "Bench dip",
        [
            "Hands at the edge of the bench",
            "Hips close to the bench",
            "Stop when the upper arms are level",
        ],
    ),
    (
        "legs",
        1,
        "barbell",
        "Back squat",
        [
            "Brace before you go down",
            "Knees follow the toes",
            "Hips at least level with the knees",
        ],
    ),
    (
        "legs",
        2,
        "machines",
        "Leg press",
        [
            "Lower back stays on the pad",
            "Lower until the knees are at 90 degrees",
            "Don't lock the knees hard",
        ],
    ),
    (
        "legs",
        3,
        "barbell",
        "Romanian deadlift",
        [
            "Push the hips back",
            "Bar close to the legs",
            "Stop when the hamstrings are tight",
        ],
    ),
    (
        "legs",
        4,
        "dumbbells",
        "Goblet squat",
        ["Hold the weight at your chest", "Elbows inside the knees", "Chest up"],
    ),
    (
        "legs",
        5,
        "dumbbells",
        "Dumbbell lunge",
        ["A long step", "Back knee nearly to the floor", "Push through the front heel"],
    ),
    (
        "legs",
        6,
        "machines",
        "Leg curl",
        ["Hips stay down", "Curl all the way", "Slow on the way back"],
    ),
    (
        "legs",
        7,
        "machines",
        "Calf raise machine",
        ["A full stretch at the bottom", "Pause at the top", "Don't bounce"],
    ),
    (
        "legs",
        8,
        "bodyweight",
        "Bulgarian split squat",
        [
            "Back foot on a bench",
            "Most weight on the front foot",
            "Straight down, not forward",
        ],
    ),
    (
        "core",
        1,
        "bodyweight",
        "Plank",
        ["One line from head to heels", "Squeeze the glutes", "Breathe"],
    ),
    (
        "core",
        2,
        "cables",
        "Cable crunch",
        ["Hips stay still", "Round the back", "Elbows towards the knees"],
    ),
    (
        "core",
        3,
        "bodyweight",
        "Hanging knee raise",
        ["No swinging", "Tuck the hips at the top", "Slow on the way down"],
    ),
    (
        "core",
        4,
        "bodyweight",
        "Dead bug",
        ["Lower back pressed to the floor", "Opposite arm and leg", "Move slowly"],
    ),
]


def upgrade() -> None:
    """Upgrade schema."""
    # ### commands auto generated by Alembic - please adjust! ###
    exercises = op.create_table(
        "exercises",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("muscle", sa.Text(), nullable=False),
        sa.Column("equipment", sa.Text(), nullable=False),
        sa.Column("rank", sa.SmallInteger(), nullable=False),
        sa.Column("cues", sa.ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column("youtube_id", sa.Text(), nullable=True),
        sa.Column("owner_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name=op.f("fk_exercises_owner_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_exercises")),
        sa.UniqueConstraint(
            "owner_id",
            "name",
            name=op.f("uq_exercises_owner_id"),
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_table(
        "workouts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("occurrence_id", sa.Uuid(), nullable=False),
        sa.Column("done_on", sa.Date(), nullable=False),
        sa.Column("muscles", sa.ARRAY(sa.Text()), nullable=False),
        sa.Column("exercise_ids", sa.ARRAY(sa.Uuid()), nullable=False),
        sa.ForeignKeyConstraint(
            ["occurrence_id"],
            ["quest_occurrences.id"],
            name=op.f("fk_workouts_occurrence_id_quest_occurrences"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_workouts_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_workouts")),
        sa.UniqueConstraint("occurrence_id", name=op.f("uq_workouts_occurrence_id")),
    )
    op.create_index(op.f("ix_workouts_user_id"), "workouts", ["user_id"], unique=False)
    op.create_table(
        "workout_sets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workout_id", sa.Uuid(), nullable=False),
        sa.Column("exercise_id", sa.Uuid(), nullable=False),
        sa.Column("weight_kg", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("reps", sa.SmallInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "reps BETWEEN 1 AND 100", name=op.f("ck_workout_sets_reps_range")
        ),
        sa.CheckConstraint(
            "weight_kg >= 0", name=op.f("ck_workout_sets_weight_not_negative")
        ),
        sa.ForeignKeyConstraint(
            ["exercise_id"],
            ["exercises.id"],
            name=op.f("fk_workout_sets_exercise_id_exercises"),
        ),
        sa.ForeignKeyConstraint(
            ["workout_id"],
            ["workouts.id"],
            name=op.f("fk_workout_sets_workout_id_workouts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_workout_sets")),
    )
    op.create_index(
        op.f("ix_workout_sets_exercise_id"),
        "workout_sets",
        ["exercise_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_workout_sets_workout_id"), "workout_sets", ["workout_id"], unique=False
    )
    op.bulk_insert(
        exercises,
        [
            {
                "id": uuid4(),
                "muscle": muscle,
                "rank": rank,
                "equipment": equipment,
                "name": name,
                "cues": cues,
            }
            for muscle, rank, equipment, name, cues in CATALOGUE
        ],
    )


def downgrade() -> None:
    """Downgrade schema."""
    # ### commands auto generated by Alembic - please adjust! ###
    op.drop_index(op.f("ix_workout_sets_workout_id"), table_name="workout_sets")
    op.drop_index(op.f("ix_workout_sets_exercise_id"), table_name="workout_sets")
    op.drop_table("workout_sets")
    op.drop_index(op.f("ix_workouts_user_id"), table_name="workouts")
    op.drop_table("workouts")
    op.drop_table("exercises")
