"""create_ingestion_tables

Revision ID: 193ac31c94fb
Revises: 
Create Date: 2026-07-05 21:56:50.109973

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '193ac31c94fb'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Enable extensions
    op.execute("CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\";")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector;")

    # 2. Create documents table
    op.execute("""
        CREATE TABLE documents (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            module_id UUID NOT NULL,
            filename VARCHAR(255) NOT NULL,
            status VARCHAR(50) NOT NULL DEFAULT 'pending',
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
        );
    """)

    # 3. Create document_chunks table with vector(384) type
    op.execute("""
        CREATE TABLE document_chunks (
            id SERIAL PRIMARY KEY,
            doc_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            module_id UUID NOT NULL,
            chunk_index INT NOT NULL,
            chunk_text TEXT NOT NULL,
            embedding vector(384) NOT NULL,
            page_number INT,
            section_title VARCHAR(255)
        );
    """)
    
    # Indexes on document_chunks
    op.execute("CREATE INDEX idx_document_chunks_doc_id ON document_chunks(doc_id);")
    op.execute("CREATE INDEX idx_document_chunks_module_id ON document_chunks(module_id);")
    op.execute("CREATE INDEX idx_document_chunks_embedding ON document_chunks USING hnsw (embedding vector_cosine_ops);")

    # 4. Create sessions table
    op.execute("""
        CREATE TABLE sessions (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            employee_id UUID NOT NULL,
            module_id UUID NOT NULL,
            status VARCHAR(50) NOT NULL DEFAULT 'active',
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
            closed_at TIMESTAMP WITH TIME ZONE
        );
    """)
    op.execute("CREATE UNIQUE INDEX uq_active_session ON sessions (employee_id, module_id) WHERE status = 'active';")

    # 5. Create messages table
    op.execute("""
        CREATE TABLE messages (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            session_id UUID NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
            role VARCHAR(50) NOT NULL,
            content TEXT NOT NULL,
            grounded BOOLEAN NOT NULL DEFAULT TRUE,
            guardrail_passed BOOLEAN NOT NULL DEFAULT TRUE,
            sources JSONB,
            model_version VARCHAR(100),
            prompt_version VARCHAR(100),
            skill_level_used VARCHAR(50),
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
        );
    """)
    op.execute("CREATE INDEX idx_messages_session_id ON messages(session_id);")

    # 6. Create feedback table
    op.execute("""
        CREATE TABLE feedback (
            id SERIAL PRIMARY KEY,
            session_id UUID NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
            message_id UUID NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
            rating VARCHAR(10) NOT NULL,
            comment TEXT,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
            CONSTRAINT uq_feedback_message UNIQUE (message_id)
        );
    """)

    # 7. Create guardrail_logs table
    op.execute("""
        CREATE TABLE guardrail_logs (
            id SERIAL PRIMARY KEY,
            employee_id UUID NOT NULL,
            module_id UUID NOT NULL,
            query_snippet VARCHAR(120) NOT NULL,
            similarity_score FLOAT NOT NULL,
            threshold FLOAT NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
        );
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS guardrail_logs CASCADE;")
    op.execute("DROP TABLE IF EXISTS feedback CASCADE;")
    op.execute("DROP TABLE IF EXISTS messages CASCADE;")
    op.execute("DROP TABLE IF EXISTS sessions CASCADE;")
    op.execute("DROP TABLE IF EXISTS document_chunks CASCADE;")
    op.execute("DROP TABLE IF EXISTS documents CASCADE;")

