import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.models.source import Source
from app.api.schemas.knowledge import SourceOut
from app.dependencies import (
    get_current_user,
    get_storage_service,
    get_ingestion_service,
    get_audit_service,
)
from app.services.storage import StorageService, StorageQuotaError
from app.services.ingestion import IngestionService
from app.services.audit import AuditService

router = APIRouter()


@router.get("/sources", response_model=list[SourceOut])
async def list_sources(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List approved and pending knowledge sources for the organization."""
    query = (
        select(Source)
        .options(selectinload(Source.chunks))
        .where(Source.organization_id == user.organization_id)
        .order_by(Source.created_at.desc())
    )
    res = await db.execute(query)
    return res.scalars().all()


@router.post("/sources", response_model=SourceOut)
async def upload_source(
    title: str = Form(...),
    access_level: str = Form("organization"),
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    storage: StorageService = Depends(get_storage_service),
    ingestion: IngestionService = Depends(get_ingestion_service),
    audit: AuditService = Depends(get_audit_service),
):
    """Upload and ingest a knowledge file (PDF/DOCX/TXT) with local free embeddings."""
    file_bytes = await file.read()
    storage_key = f"knowledge/{user.organization_id}/{uuid.uuid4()}_{file.filename}"
    try:
        await storage.save_file(storage_key, file_bytes)
    except StorageQuotaError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc

    local_path = storage.get_local_path(storage_key)
    fname = file.filename or "document.txt"
    source_type = fname.split(".")[-1].lower() if "." in fname else "txt"

    source = await ingestion.ingest_file(
        db=db,
        organization_id=user.organization_id,
        file_path=local_path,
        title=title,
        source_type=source_type,
        uploaded_by=user.id,
    )

    chunks_count = source.metadata_json.get("total_chunks", 0)
    await audit.record(
        db=db,
        organization_id=user.organization_id,
        actor_id=user.id,
        action="knowledge_source_ingested",
        entity_type="source",
        entity_id=source.id,
        details={
            "title": title,
            "source_type": source_type,
            "chunks_count": chunks_count,
        },
    )

    q = select(Source).options(selectinload(Source.chunks)).where(Source.id == source.id)
    r = await db.execute(q)
    return r.scalar_one()


@router.post("/sources/{id}/approve")
async def approve_source(
    id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    q = select(Source).where(
        Source.id == id, Source.organization_id == user.organization_id
    )
    res = await db.execute(q)
    source = res.scalar_one_or_none()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")

    source.approval_status = "approved"
    await db.commit()
    return {"status": "approved", "source_id": str(source.id)}
