import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from langgraph.types import Command
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.models.document import Document
from app.models.audit import WorkflowRun
from app.api.schemas.workflows import GenerateRequest, ResumeRequest, WorkflowStateOut
from app.dependencies import get_current_user, get_graph

router = APIRouter()

@router.post("/{document_id}/start", response_model=WorkflowStateOut)
async def start_workflow(
    document_id: uuid.UUID,
    body: GenerateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    graph = Depends(get_graph)
):
    """
    Initiates the controlled LangGraph workflow for a document.
    Coordinates requirement extraction, planning, retrieval, drafting, and review.
    """
    doc_q = select(Document).where(Document.id == document_id, Document.organization_id == user.organization_id)
    res = await db.execute(doc_q)
    doc = res.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    thread_id = f"thread_{doc.id}_{uuid.uuid4().hex[:8]}"

    # Record workflow run
    wf_run = WorkflowRun(
        organization_id=user.organization_id,
        document_id=doc.id,
        thread_id=thread_id,
        status="running"
    )
    db.add(wf_run)
    await db.commit()

    config = {"configurable": {"thread_id": thread_id}}
    initial_state = {
        "organization_id": str(user.organization_id),
        "user_id": str(user.id),
        "document_id": str(doc.id),
        "thread_id": thread_id,
        "title": doc.title,
        "request": body.request,
        "document_type": doc.document_type,
        "input_mode": body.input_mode,
        "source_text": doc.title,
        "template_id": body.template_id or (str(doc.template_id) if doc.template_id else None),
        "user_inputs": body.user_inputs,
        "review_attempts": 0,
        "workflow_status": "running"
    }

    try:
        result = await graph.ainvoke(initial_state, config=config)
    except Exception as e:
        wf_run.status = "failed"
        await db.commit()
        raise HTTPException(status_code=500, detail=f"Workflow execution failed: {str(e)}")

    interrupts = []
    if "__interrupt__" in result:
        interrupts = [item.value for item in result["__interrupt__"]]
        wf_run.status = "waiting_for_input"
    else:
        wf_run.status = result.get("workflow_status", "completed")
        wf_run.completed_at = datetime.now(timezone.utc)

    await db.commit()

    return WorkflowStateOut(
        status=wf_run.status,
        thread_id=thread_id,
        interrupts=interrupts,
        result=result
    )

@router.post("/{thread_id}/resume", response_model=WorkflowStateOut)
async def resume_workflow(
    thread_id: str,
    body: ResumeRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    graph = Depends(get_graph)
):
    """
    Resumes an interrupted workflow (e.g. providing missing client inputs).
    """
    wf_q = select(WorkflowRun).where(
        WorkflowRun.thread_id == thread_id,
        WorkflowRun.organization_id == user.organization_id
    )
    res = await db.execute(wf_q)
    wf_run = res.scalar_one_or_none()
    if not wf_run:
        raise HTTPException(status_code=404, detail="Active workflow thread not found")

    config = {"configurable": {"thread_id": thread_id}}

    try:
        result = await graph.ainvoke(Command(resume=body.answers), config=config)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to resume workflow: {str(e)}")

    interrupts = []
    if "__interrupt__" in result:
        interrupts = [item.value for item in result["__interrupt__"]]
        wf_run.status = "waiting_for_input"
    else:
        wf_run.status = result.get("workflow_status", "completed")
        wf_run.completed_at = datetime.now(timezone.utc)

    await db.commit()

    return WorkflowStateOut(
        status=wf_run.status,
        thread_id=thread_id,
        interrupts=interrupts,
        result=result
    )

@router.get("/{thread_id}", response_model=WorkflowStateOut)
async def get_workflow_state(
    thread_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    graph = Depends(get_graph)
):
    wf_q = select(WorkflowRun).where(
        WorkflowRun.thread_id == thread_id,
        WorkflowRun.organization_id == user.organization_id
    )
    res = await db.execute(wf_q)
    wf_run = res.scalar_one_or_none()
    if not wf_run:
        raise HTTPException(status_code=404, detail="Workflow run not found")

    config = {"configurable": {"thread_id": thread_id}}
    state_snapshot = await graph.aget_state(config)

    interrupts = []
    if state_snapshot and state_snapshot.tasks:
        for t in state_snapshot.tasks:
            if t.interrupts:
                interrupts.extend([i.value for i in t.interrupts])

    return WorkflowStateOut(
        status=wf_run.status,
        thread_id=thread_id,
        interrupts=interrupts,
        result=state_snapshot.values if state_snapshot else None
    )
