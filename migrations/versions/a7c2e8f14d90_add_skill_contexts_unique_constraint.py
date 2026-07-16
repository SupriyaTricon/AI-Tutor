"""add_skill_contexts_unique_constraint

Revision ID: a7c2e8f14d90
Revises: f3a1c9d2b7e4
Create Date: 2026-07-20 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a7c2e8f14d90'
down_revision: Union[str, None] = 'f3a1c9d2b7e4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # skill_contexts is now actually written to (synced from Team 2's roadmap
    # API on session creation / roadmap listing) rather than only read. It
    # needs to behave as a single-row-per-(user, skill) cache that gets
    # upserted on each sync — CLAUDE.md already documented this constraint,
    # but the original migration never created it.
    op.execute(
        "ALTER TABLE skill_contexts ADD CONSTRAINT uq_skill_contexts_user_skill "
        "UNIQUE (user_id, skill_id);"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE skill_contexts DROP CONSTRAINT IF EXISTS uq_skill_contexts_user_skill;")
