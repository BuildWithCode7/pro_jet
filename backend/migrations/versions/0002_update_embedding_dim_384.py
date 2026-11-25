"""update source_chunks embedding dimension to 384 for local sentence-transformers

Revision ID: 0002_update_embedding_dim_384
Revises: 0001_initial_schema
Create Date: 2026-11-26 00:26:00
"""
from typing import Sequence, Union
from alembic import op

revision: str = "0002_update_embedding_dim_384"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    # Prevent mixing embeddings across incompatible models (e.g. 1536-dim OpenAI vs 384-dim MiniLM)
    op.execute("DROP INDEX IF EXISTS source_chunks_embedding_idx")
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM information_schema.columns
                WHERE table_name = 'source_chunks' AND column_name = 'embedding'
            ) THEN
                UPDATE source_chunks
                SET embedding = NULL
                WHERE embedding IS NOT NULL
                  AND vector_dims(embedding) <> 384;

                ALTER TABLE source_chunks
                ALTER COLUMN embedding TYPE VECTOR(384);
            END IF;
        END $$;
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS source_chunks_embedding_idx "
        "ON source_chunks USING hnsw (embedding vector_cosine_ops)"
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute("DROP INDEX IF EXISTS source_chunks_embedding_idx")
    op.execute("UPDATE source_chunks SET embedding = NULL WHERE embedding IS NOT NULL")
    op.execute("ALTER TABLE source_chunks ALTER COLUMN embedding TYPE VECTOR(1536)")
    op.execute(
        "CREATE INDEX IF NOT EXISTS source_chunks_embedding_idx "
        "ON source_chunks USING hnsw (embedding vector_cosine_ops)"
    )
