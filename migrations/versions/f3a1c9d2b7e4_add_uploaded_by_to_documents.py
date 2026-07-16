"""add_uploaded_by_to_documents

Revision ID: f3a1c9d2b7e4
Revises: 0eb9e2a9919f
Create Date: 2026-07-16 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f3a1c9d2b7e4'
down_revision: Union[str, None] = '0eb9e2a9919f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # user_id is now passed explicitly on every request (v1.1 API contract),
    # including document upload — track the uploader so per-user analytics
    # (total_documents_uploaded) can be computed without a cross-DB join.
    op.execute("ALTER TABLE documents ADD COLUMN uploaded_by UUID;")
    op.execute("CREATE INDEX idx_documents_uploaded_by ON documents(uploaded_by);")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_documents_uploaded_by;")
    op.execute("ALTER TABLE documents DROP COLUMN IF EXISTS uploaded_by;")
