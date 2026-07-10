"""create_mock_shared_tables

Revision ID: 0eb9e2a9919f
Revises: 193ac31c94fb
Create Date: 2026-07-05 23:38:15.737971

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0eb9e2a9919f'
down_revision: Union[str, None] = '193ac31c94fb'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create shared schema and tables
    op.execute("CREATE SCHEMA IF NOT EXISTS shared;")
    op.execute("""
        CREATE TABLE IF NOT EXISTS shared.users (
            user_id UUID PRIMARY KEY,
            gmail VARCHAR(255) NOT NULL,
            user_role VARCHAR(255) NOT NULL,
            reports_to UUID,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
            username VARCHAR(255)
        );
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS shared.user_skill_details (
            skill_id UUID NOT NULL,
            user_id UUID NOT NULL REFERENCES shared.users(user_id) ON DELETE CASCADE,
            "current_role" VARCHAR(255),
            targeted_role VARCHAR(255),
            skills_assessment JSONB NOT NULL DEFAULT '{}'::jsonb,
            skills_gap_analysis JSONB NOT NULL DEFAULT '{}'::jsonb,
            role_alignment VARCHAR(255),
            resume_path VARCHAR(255),
            is_skill_path_completed VARCHAR(50) NOT NULL DEFAULT 'no',
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
            PRIMARY KEY (skill_id, user_id)
        );
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS shared.user_skill_details CASCADE;")
    op.execute("DROP TABLE IF EXISTS shared.users CASCADE;")
    op.execute("DROP SCHEMA IF EXISTS shared CASCADE;")
