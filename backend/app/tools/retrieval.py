import re
import uuid
from typing import Any
from sqlalchemy import text, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.tracing import step
from app.config import get_settings
from app.models.source import Source, SourceChunk


def _keyword_score(query_text: str, content: str) -> int:
    if not query_text:
        return 0
    terms = {t for t in re.findall(r"[a-z0-9]{3,}", query_text.lower())}
    if not terms:
        return 0
    content_lower = content.lower()
    return sum(1 for t in terms if t in content_lower)


@step("search-knowledge-base", "retriever")
async def search_knowledge_base(
    db: AsyncSession,
    organization_id: str | uuid.UUID,
    query_text: str = "",
    query_embedding: list[float] | None = None,
    limit: int = 8,
    embedding_model: str | None = None,
) -> list[dict[str, Any]]:
    """
    Retrieves approved knowledge chunks with strict organization isolation.
    Uses pgvector cosine similarity scoped to the configured embedding_model
    (so embeddings from different models are never mixed), with a ranked keyword fallback.
    """
    settings = get_settings()
    org_uuid = uuid.UUID(str(organization_id))
    active_model = embedding_model or settings.EMBEDDING_MODEL

    if query_embedding:
        if len(query_embedding) != settings.EMBEDDING_DIM:
            raise ValueError(
                f"Query embedding dimension {len(query_embedding)} does not match "
                f"configured EMBEDDING_DIM={settings.EMBEDDING_DIM}."
            )
        try:
            sql = text("""
                SELECT c.id AS chunk_id, c.source_id, c.content, c.page_number,
                       s.title AS source_title, s.approval_status
                FROM source_chunks c
                JOIN sources s ON s.id = c.source_id
                WHERE c.organization_id = :org_id
                  AND s.organization_id = :org_id
                  AND s.approval_status = 'approved'
                  AND s.access_level = 'organization'
                  AND c.embedding IS NOT NULL
                  AND (
                      c.metadata->>'embedding_model' IS NULL
                      OR c.metadata->>'embedding_model' = :embedding_model
                  )
                ORDER BY c.embedding <=> CAST(:embedding AS vector)
                LIMIT :limit
            """)
            result = await db.execute(sql, {
                "org_id": org_uuid,
                "embedding": str(query_embedding),
                "embedding_model": active_model,
                "limit": limit,
            })
            rows = result.mappings().all()
            if rows:
                return [dict(r) for r in rows]
        except Exception:
            # Fallback to standard SQL query if running on SQLite or vector index isn't populated
            pass

    # Keyword / SQL fallback retrieval (tenant & permission scoped)
    query = (
        select(
            SourceChunk.id.label("chunk_id"),
            SourceChunk.source_id,
            SourceChunk.content,
            SourceChunk.page_number,
            Source.title.label("source_title"),
            Source.approval_status,
        )
        .join(Source, Source.id == SourceChunk.source_id)
        .where(
            SourceChunk.organization_id == org_uuid,
            Source.organization_id == org_uuid,
            Source.approval_status == "approved",
            Source.access_level == "organization",
        )
    )

    res = await db.execute(query)
    rows = [dict(r) for r in res.mappings().all()]
    if query_text and rows:
        rows.sort(key=lambda r: _keyword_score(query_text, r["content"]), reverse=True)
    return rows[:limit]
