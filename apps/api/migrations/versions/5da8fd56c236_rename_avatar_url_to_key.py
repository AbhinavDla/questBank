"""rename avatar url to key

Revision ID: 5da8fd56c236
Revises: c87d02bff1eb
Create Date: 2027-01-02 09:16:21.730764

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "5da8fd56c236"
down_revision: str | Sequence[str] | None = "c87d02bff1eb"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column("users", "avatar_url", new_column_name="avatar_key")


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column("users", "avatar_key", new_column_name="avatar_url")
