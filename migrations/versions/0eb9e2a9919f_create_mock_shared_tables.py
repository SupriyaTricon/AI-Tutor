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
    # Create modules table
    op.execute("""
        CREATE TABLE IF NOT EXISTS modules (
            id UUID PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            description TEXT
        );
    """)

    # Create employees table
    op.execute("""
        CREATE TABLE IF NOT EXISTS employees (
            id UUID PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            email VARCHAR(255) NOT NULL UNIQUE,
            skill_level VARCHAR(50) NOT NULL DEFAULT 'intermediate'
        );
    """)

    # Create employee_modules table
    op.execute("""
        CREATE TABLE IF NOT EXISTS employee_modules (
            employee_id UUID REFERENCES employees(id) ON DELETE CASCADE,
            module_id UUID REFERENCES modules(id) ON DELETE CASCADE,
            PRIMARY KEY (employee_id, module_id)
        );
    """)

    # Seed default mock module
    op.execute("""
        INSERT INTO modules (id, name, description)
        VALUES ('99999999-9999-9999-9999-999999999999', 'Test Module', 'Local testing module')
        ON CONFLICT (id) DO NOTHING;
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS employee_modules CASCADE;")
    op.execute("DROP TABLE IF EXISTS employees CASCADE;")
    op.execute("DROP TABLE IF EXISTS modules CASCADE;")

