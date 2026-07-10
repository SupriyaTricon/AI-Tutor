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

    # 2. Create skill_contexts table
    op.execute("""
        CREATE TABLE skill_contexts (
            id SERIAL PRIMARY KEY,
            skill_id UUID NOT NULL,
            user_id UUID NOT NULL,
            skill_name VARCHAR(255) NOT NULL,
            target_role VARCHAR(255) NOT NULL,
            roadmap_id UUID,
            allowed_topics TEXT[] NOT NULL,
            courses JSONB NOT NULL DEFAULT '[]'::jsonb,
            skill_level VARCHAR(50) NOT NULL,
            synced_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
        );
    """)

    # 3. Create documents table with serial integer primary key
    op.execute("""
        CREATE TABLE documents (
            id SERIAL PRIMARY KEY,
            skill_id UUID NOT NULL,
            title VARCHAR(255) NOT NULL,
            source VARCHAR(50) NOT NULL DEFAULT 'upload',
            storage_path VARCHAR(255),
            status VARCHAR(50) NOT NULL DEFAULT 'pending',
            page_count INT,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
        );
    """)

    # 4. Create document_chunks table with integer document_id REFERENCES documents(id)
    op.execute("""
        CREATE TABLE document_chunks (
            id SERIAL PRIMARY KEY,
            document_id INT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            skill_id UUID NOT NULL,
            chunk_index INT NOT NULL,
            chunk_text TEXT NOT NULL,
            embedding vector(384) NOT NULL,
            page_number INT,
            section_title VARCHAR(255),
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
        );
    """)
    
    # Indexes on document_chunks
    op.execute("CREATE INDEX idx_document_chunks_document_id ON document_chunks(document_id);")
    op.execute("CREATE INDEX idx_document_chunks_skill_id ON document_chunks(skill_id);")
    op.execute("CREATE INDEX idx_document_chunks_embedding ON document_chunks USING hnsw (embedding vector_cosine_ops);")

    # 5. Create sessions table with serial id
    op.execute("""
        CREATE TABLE sessions (
            id SERIAL PRIMARY KEY,
            user_id UUID NOT NULL,
            skill_id UUID NOT NULL,
            skill_context_id INT NOT NULL REFERENCES skill_contexts(id) ON DELETE CASCADE,
            document_id INT REFERENCES documents(id) ON DELETE SET NULL,
            status VARCHAR(50) NOT NULL DEFAULT 'active',
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
            ended_at TIMESTAMP WITH TIME ZONE
        );
    """)
    op.execute("CREATE UNIQUE INDEX uq_active_session ON sessions (user_id, skill_id) WHERE status = 'active';")

    # 6. Create messages table with serial id and integer session_id
    op.execute("""
        CREATE TABLE messages (
            id SERIAL PRIMARY KEY,
            session_id INT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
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

    # 7. Create feedback table with serial id and integer message_id
    op.execute("""
        CREATE TABLE feedback (
            id SERIAL PRIMARY KEY,
            message_id INT NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
            user_id UUID NOT NULL,
            rating VARCHAR(10) NOT NULL,
            comment TEXT,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
            CONSTRAINT uq_feedback_message UNIQUE (message_id)
        );
    """)

    # 8. Create guardrail_logs table with serial id
    op.execute("""
        CREATE TABLE guardrail_logs (
            id SERIAL PRIMARY KEY,
            user_id UUID NOT NULL,
            session_id INT REFERENCES sessions(id) ON DELETE SET NULL,
            skill_id UUID,
            check_type VARCHAR(50) NOT NULL,
            result VARCHAR(50) NOT NULL,
            query_snippet VARCHAR(120) NOT NULL,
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
    op.execute("DROP TABLE IF EXISTS skill_contexts CASCADE;")
