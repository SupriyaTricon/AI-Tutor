"""make_skill_id_nullable

Revision ID: c8d2e4f6a1b3
Revises: f3a1c9d2b7e4
Create Date: 2026-07-21 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'c8d2e4f6a1b3'
down_revision: Union[str, None] = 'b3f6a91d5c2e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Allow skill_id to be NULL in documents and document_chunks to support global unscoped documents
    op.execute("ALTER TABLE documents ALTER COLUMN skill_id DROP NOT NULL;")
    op.execute("ALTER TABLE document_chunks ALTER COLUMN skill_id DROP NOT NULL;")


def downgrade() -> None:
    op.execute("ALTER TABLE document_chunks ALTER COLUMN skill_id SET NOT NULL;")
    op.execute("ALTER TABLE documents ALTER COLUMN skill_id SET NOT NULL;")
