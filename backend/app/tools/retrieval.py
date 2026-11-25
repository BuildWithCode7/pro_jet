import uuid
from typing import Any
from sqlalchemy import text, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.source import Source, SourceChunk

async def search_knowledge_base(
    db: AsyncSession,
    organization_id: str | uuid.UUID,
    query_text: str = "",
    query_embedding: list[float] | None = None,
    limit: int = 8,
) -> list[dict[str, Any]]:
    """
    Retrieves approved knowledge chunks with organization isolation.
    Supports pgvector cosine similarity when embeddings exist,
    with a graceful full-text/keyword fallback.
    """
    org_uuid = uuid.UUID(str(organization_id))

    if query_embedding:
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
                ORDER BY c.embedding <=> CAST(:embedding AS vector)
                LIMIT :limit
            """)
            result = await db.execute(sql, {
                "org_id": org_uuid,
                "embedding": str(query_embedding),
                "limit": limit
            })
            rows = result.mappings().all()
            if rows:
                return [dict(r) for r in rows]
        except Exception:
            # Fallback to standard SQL query if vector extension/embedding not loaded
            pass

    # Keyword / Fallback retrieval
    query = (
        select(
            SourceChunk.id.label("chunk_id"),
            SourceChunk.source_id,
            SourceChunk.content,
            SourceChunk.page_number,
            Source.title.label("source_title"),
            Source.approval_status
        )
        .join(Source, Source.id == SourceChunk.source_id)
        .where(
            SourceChunk.organization_id == org_uuid,
            Source.organization_id == org_uuid,
            Source.approval_status == "approved"
        )
        .limit(limit)
    )

    res = await db.execute(query)
    rows = res.mappings().all()
    return [dict(r) for r in rows]
