import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.models.template import Template
from app.api.schemas.templates import TemplateOut
from app.dependencies import (
    get_current_user,
    get_storage_service,
    get_audit_service
)
from app.services.storage import StorageService
from app.services.audit import AuditService

router = APIRouter()

@router.get("", response_model=list[TemplateOut])
async def list_templates(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """List approved corporate templates."""
    query = (
        select(Template)
        .where(
            Template.organization_id == user.organization_id,
            Template.is_approved.is_(True)
        )
        .order_by(Template.created_at.desc())
    )
    res = await db.execute(query)
    return res.scalars().all()

@router.post("", response_model=TemplateOut)
async def upload_template(
    name: str = Form(...),
    description: str | None = Form(None),
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    storage: StorageService = Depends(get_storage_service),
    audit: AuditService = Depends(get_audit_service),
):
    """Upload branded corporate DOCX template."""
    file_bytes = await file.read()
    storage_key = f"templates/{user.organization_id}/{uuid.uuid4()}_{file.filename}"
    await storage.save_file(storage_key, file_bytes)

    tmpl = Template(
        organization_id=user.organization_id,
        name=name,
        description=description,
        version=1,
        storage_key=storage_key,
        is_approved=True  # Auto-approved for MVP
    )
    db.add(tmpl)
    await db.commit()
    await db.refresh(tmpl)

    await audit.record(
        db=db,
        organization_id=user.organization_id,
        actor_id=user.id,
        action="template_uploaded",
        entity_type="template",
        entity_id=tmpl.id,
        details={"name": name, "storage_key": storage_key}
    )

    return tmpl
