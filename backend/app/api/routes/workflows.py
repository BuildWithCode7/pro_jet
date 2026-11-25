import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from langgraph.types import Command
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.models.document import Document
from app.models.audit import WorkflowRun
from app.api.schemas.workflows import GenerateRequest, ResumeRequest, WorkflowStateOut
from app.dependencies import get_current_user, get_graph, get_storage_service
from app.llm.base import LLMConfigurationError, LLMProviderError, LLMQuotaExceededError
from app.services.storage import StorageService

router = APIRouter()


@router.post("/{document_id}/start", response_model=WorkflowStateOut)
async def start_workflow(
    document_id: uuid.UUID,
    body: GenerateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    graph=Depends(get_graph),
    storage: StorageService = Depends(get_storage_service),
):
    """
    Initiates the controlled LangGraph workflow for a document.
    Coordinates requirement extraction, planning, retrieval, drafting, and review.
    """
    doc_q = select(Document).where(
        Document.id == document_id, Document.organization_id == user.organization_id
    )
    res = await db.execute(doc_q)
    doc = res.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    thread_id = f"thread_{doc.id}_{uuid.uuid4().hex[:8]}"

    wf_run = WorkflowRun(
        organization_id=user.organization_id,
        document_id=doc.id,
        thread_id=thread_id,
        status="running",
    )
    db.add(wf_run)
    await db.commit()

    # Load extracted RFP/brief text if saved during document creation
    source_text = doc.title
    text_key = f"documents/{user.organization_id}/{doc.id}_source_text.txt"
    try:
        raw_bytes = await storage.get_file_bytes(text_key)
        decoded = raw_bytes.decode("utf-8", errors="ignore").strip()
        if decoded:
            source_text = decoded
    except FileNotFoundError:
        if body.request:
            source_text = body.request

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
        "source_text": source_text,
        "template_id": body.template_id or (str(doc.template_id) if doc.template_id else None),
        "user_inputs": body.user_inputs,
        "review_attempts": 0,
        "workflow_status": "running",
    }

    try:
        result = await graph.ainvoke(initial_state, config=config)
    except LLMQuotaExceededError as exc:
        wf_run.status = "failed"
        await db.commit()
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except (LLMConfigurationError, LLMProviderError) as exc:
        wf_run.status = "failed"
        await db.commit()
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        wf_run.status = "failed"
        await db.commit()
        raise HTTPException(status_code=500, detail=f"Workflow execution failed: {exc}") from exc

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
        result=result,
    )


@router.post("/{thread_id}/resume", response_model=WorkflowStateOut)
async def resume_workflow(
    thread_id: str,
    body: ResumeRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    graph=Depends(get_graph),
):
    """
    Resumes an interrupted workflow (e.g. providing missing client inputs).
    """
    wf_q = select(WorkflowRun).where(
        WorkflowRun.thread_id == thread_id,
        WorkflowRun.organization_id == user.organization_id,
    )
    res = await db.execute(wf_q)
    wf_run = res.scalar_one_or_none()
    if not wf_run:
        raise HTTPException(status_code=404, detail="Active workflow thread not found")

    config = {"configurable": {"thread_id": thread_id}}

    try:
        result = await graph.ainvoke(Command(resume=body.answers), config=config)
    except LLMQuotaExceededError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except (LLMConfigurationError, LLMProviderError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to resume workflow: {exc}") from exc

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
        result=result,
    )


@router.get("/{thread_id}", response_model=WorkflowStateOut)
async def get_workflow_state(
    thread_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    graph=Depends(get_graph),
):
    wf_q = select(WorkflowRun).where(
        WorkflowRun.thread_id == thread_id,
        WorkflowRun.organization_id == user.organization_id,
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
        result=state_snapshot.values if state_snapshot else None,
    )
