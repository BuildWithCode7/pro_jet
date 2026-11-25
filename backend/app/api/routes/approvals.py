import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from langgraph.types import Command

from app.database import get_db
from app.models.user import User
from app.models.document import Document, DocumentVersion
from app.models.approval import Approval
from app.api.schemas.approvals import ApprovalActionRequest, ApprovalOut
from app.dependencies import (
    get_current_user,
    require_role,
    get_audit_service,
    get_graph
)
from app.services.audit import AuditService

router = APIRouter()

@router.get("", response_model=list[ApprovalOut])
async def list_pending_approvals(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """List pending approvals awaiting authorized sign-off."""
    query = (
        select(Approval)
        .where(
            Approval.organization_id == user.organization_id,
            Approval.status == "pending"
        )
        .order_by(Approval.created_at.desc())
    )
    res = await db.execute(query)
    return res.scalars().all()

@router.post("/{document_id}/submit-for-approval", response_model=ApprovalOut)
async def submit_for_approval(
    document_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    audit: AuditService = Depends(get_audit_service)
):
    """Create a pending approval record bound to the latest document version content hash."""
    doc_q = select(Document).where(Document.id == document_id, Document.organization_id == user.organization_id)
    res = await db.execute(doc_q)
    doc = res.scalar_one_or_none()
    if not doc or not doc.current_version_id:
        raise HTTPException(status_code=404, detail="Document has no draft version to approve")

    ver_q = select(DocumentVersion).where(DocumentVersion.id == doc.current_version_id)
    v_res = await db.execute(ver_q)
    version = v_res.scalar_one_or_none()
    if not version:
        raise HTTPException(status_code=404, detail="Version not found")

    approval = Approval(
        organization_id=user.organization_id,
        document_id=doc.id,
        version_id=version.id,
        approver_id=user.id,
        status="pending",
        version_hash=version.content_hash
    )
    db.add(approval)
    doc.status = "pending_approval"
    await db.commit()
    await db.refresh(approval)

    await audit.record(
        db=db,
        organization_id=user.organization_id,
        document_id=doc.id,
        actor_id=user.id,
        action="submitted_for_approval",
        details={"version_id": str(version.id), "version_hash": version.content_hash}
    )

    return approval

@router.post("/{approval_id}/decision", response_model=ApprovalOut)
async def record_approval_decision(
    approval_id: uuid.UUID,
    body: ApprovalActionRequest,
    thread_id: str | None = None,
    user: User = Depends(require_role(["approver", "admin"])),
    db: AsyncSession = Depends(get_db),
    audit: AuditService = Depends(get_audit_service),
    graph = Depends(get_graph)
):
    """
    Authorized human approver signs off or rejects the proposal.
    Verifies that the submitted version hash strictly matches the pending version hash.
    Resumes LangGraph human approval interrupt.
    """
    appr_q = select(Approval).where(
        Approval.id == approval_id,
        Approval.organization_id == user.organization_id
    )
    res = await db.execute(appr_q)
    approval = res.scalar_one_or_none()
    if not approval:
        raise HTTPException(status_code=404, detail="Approval request not found")

    if approval.version_hash != body.version_hash:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Approval version hash mismatch! Document was modified. Expected {approval.version_hash}, got {body.version_hash}"
        )

    approval.status = "approved" if body.approved else "rejected"
    approval.comments = body.comments
    approval.approver_id = user.id
    approval.approved_at = datetime.now(timezone.utc)

    doc_q = select(Document).where(Document.id == approval.document_id)
    d_res = await db.execute(doc_q)
    doc = d_res.scalar_one_or_none()
    if doc:
        doc.status = "approved" if body.approved else "rejected"

    await db.commit()
    await db.refresh(approval)

    # Resume graph if thread_id provided
    if thread_id:
        try:
            config = {"configurable": {"thread_id": thread_id}}
            await graph.ainvoke(
                Command(resume={
                    "approved": body.approved,
                    "version_hash": body.version_hash,
                    "approver_id": str(user.id),
                    "comments": body.comments or ""
                }),
                config=config
            )
        except Exception:
            pass

    await audit.record(
        db=db,
        organization_id=user.organization_id,
        document_id=approval.document_id,
        actor_id=user.id,
        action=f"document_{approval.status}",
        details={
            "approval_id": str(approval.id),
            "version_hash": body.version_hash,
            "comments": body.comments
        }
    )

    return approval
