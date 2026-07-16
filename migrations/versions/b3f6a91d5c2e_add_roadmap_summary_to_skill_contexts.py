"""add_roadmap_summary_to_skill_contexts

Revision ID: b3f6a91d5c2e
Revises: a7c2e8f14d90
Create Date: 2026-07-16 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b3f6a91d5c2e'
down_revision: Union[str, None] = 'a7c2e8f14d90'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Team 2's roadmap payload includes a plan.summary — cache it alongside
    # the rest of the synced roadmap data so the LLM prompt can ground itself
    # in "what this roadmap is about" without an extra Team 2 call per message.
    op.execute("ALTER TABLE skill_contexts ADD COLUMN roadmap_summary TEXT;")


def downgrade() -> None:
    op.execute("ALTER TABLE skill_contexts DROP COLUMN IF EXISTS roadmap_summary;")
