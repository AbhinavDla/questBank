"""index open occurrences

Revision ID: 69069320e08b
Revises: 62ac454cfa87
Create Date: 2027-01-01 05:04:39.727786

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "69069320e08b"
down_revision: str | Sequence[str] | None = "62ac454cfa87"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # CONCURRENTLY: people can go on writing while the index is built. It isn't
    # allowed inside a transaction, so this block runs outside of one.
    with op.get_context().autocommit_block():
        op.create_index(
            "ix_quest_occurrences_open",
            "quest_occurrences",
            ["local_date"],
            postgresql_where=sa.text("status = 'pending'"),
            postgresql_concurrently=True,
        )


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.drop_index(
            "ix_quest_occurrences_open",
            table_name="quest_occurrences",
            postgresql_concurrently=True,
        )
