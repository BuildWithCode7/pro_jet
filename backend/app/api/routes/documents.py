import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.models.document import Document, DocumentVersion
from app.api.schemas.documents import DocumentOut, DocumentDetailOut, VersionOut
from app.dependencies import (
    get_current_user,
    get_storage_service,
    get_audit_service,
)
from app.services.storage import StorageService, StorageQuotaError
from app.services.audit import AuditService
from app.services.ingestion import extract_text_from_pdf, extract_text_from_docx, clean_text
from app.tools.exporting import export_pdf_from_docx

router = APIRouter()


@router.post("", response_model=DocumentOut)
async def create_document(
    title: str = Form(...),
    document_type: str = Form("proposal"),
    input_mode: str = Form("rfp"),
    template_id: str | None = Form(None),
    file: UploadFile | None = File(None),
    raw_text: str | None = Form(None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    storage: StorageService = Depends(get_storage_service),
    audit: AuditService = Depends(get_audit_service),
):
    """
    Creates a new document either from an uploaded RFP (PDF/DOCX) or scratch brief.
    """
    tmpl_uuid = uuid.UUID(template_id) if template_id else None

    source_text = raw_text or ""

    if file:
        file_bytes = await file.read()
        storage_key = f"uploads/{user.organization_id}/{uuid.uuid4()}_{file.filename}"
        try:
            await storage.save_file(storage_key, file_bytes)
        except StorageQuotaError as exc:
            raise HTTPException(status_code=413, detail=str(exc)) from exc

        local_path = storage.get_local_path(storage_key)
        fname = (file.filename or "").lower()
        if fname.endswith(".pdf"):
            pages = extract_text_from_pdf(local_path)
            source_text = "\n\n".join(p["text"] for p in pages)
        elif fname.endswith((".docx", ".doc")):
            pages = extract_text_from_docx(local_path)
            source_text = "\n\n".join(p["text"] for p in pages)
        else:
            source_text = clean_text(file_bytes.decode("utf-8", errors="ignore"))

    doc = Document(
        organization_id=user.organization_id,
        owner_id=user.id,
        template_id=tmpl_uuid,
        title=title,
        document_type=document_type,
        status="uploaded",
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    # Persist extracted RFP/brief text in storage so workflow start reads real document contents
    if source_text:
        text_key = f"documents/{user.organization_id}/{doc.id}_source_text.txt"
        await storage.save_file(text_key, source_text.encode("utf-8"))

    await audit.record(
        db=db,
        organization_id=user.organization_id,
        document_id=doc.id,
        actor_id=user.id,
        action="document_created",
        details={
            "input_mode": input_mode,
            "has_file": file is not None,
            "char_count": len(source_text),
        },
    )

    return doc


@router.get("", response_model=list[DocumentOut])
async def list_documents(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = (
        select(Document)
        .where(Document.organization_id == user.organization_id)
        .order_by(Document.created_at.desc())
    )
    res = await db.execute(query)
    return res.scalars().all()


@router.get("/{id}", response_model=DocumentDetailOut)
async def get_document(
    id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = (
        select(Document)
        .options(
            selectinload(Document.versions).selectinload(DocumentVersion.citations)
        )
        .where(Document.id == id, Document.organization_id == user.organization_id)
    )
    res = await db.execute(query)
    doc = res.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    current_ver = None
    if doc.current_version_id:
        for v in doc.versions:
            if v.id == doc.current_version_id:
                current_ver = v
                break

    return DocumentDetailOut(
        id=doc.id,
        organization_id=doc.organization_id,
        owner_id=doc.owner_id,
        template_id=doc.template_id,
        title=doc.title,
        document_type=doc.document_type,
        status=doc.status,
        current_version_id=doc.current_version_id,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        current_version=VersionOut.model_validate(current_ver) if current_ver else None,
        versions=[VersionOut.model_validate(v) for v in doc.versions],
    )


@router.get("/{id}/versions", response_model=list[VersionOut])
async def get_document_versions(
    id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = (
        select(DocumentVersion)
        .options(selectinload(DocumentVersion.citations))
        .where(
            DocumentVersion.document_id == id,
            DocumentVersion.organization_id == user.organization_id,
        )
        .order_by(DocumentVersion.version_number.desc())
    )
    res = await db.execute(query)
    return res.scalars().all()


@router.get("/{id}/export")
async def download_export(
    id: uuid.UUID,
    format: str = Query("docx", pattern="^(docx|pdf)$"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    storage: StorageService = Depends(get_storage_service),
):
    """Download approved DOCX or LibreOffice-converted PDF export file."""
    doc_q = select(Document).where(
        Document.id == id, Document.organization_id == user.organization_id
    )
    res = await db.execute(doc_q)
    doc = res.scalar_one_or_none()
    if not doc or not doc.current_version_id:
        raise HTTPException(status_code=404, detail="Document or approved version not found")

    out_name = f"exports/doc_{doc.id}_v{doc.current_version_id}.docx"
    file_path = storage.get_local_path(out_name)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Exported DOCX file not yet generated or found.")

    if format == "pdf":
        try:
            pdf_path = export_pdf_from_docx(str(file_path))
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return FileResponse(
            path=pdf_path,
            filename=f"{doc.title.replace(' ', '_')}_Export.pdf",
            media_type="application/pdf",
        )

    return FileResponse(
        path=str(file_path),
        filename=f"{doc.title.replace(' ', '_')}_Export.docx",
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
