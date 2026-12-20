import uuid
from fastapi import APIRouter, Depends, HTTPException
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.returns_agent.schemas import ReturnAgentRequest, ReturnAgentResponse
from app.database import get_db
from app.services.tracing import run_graph
from app.dependencies import get_audit_service, get_current_user, get_returns_graph
from app.llm.base import LLMConfigurationError, LLMProviderError, LLMQuotaExceededError
from app.models.user import User
from app.services.audit import AuditService

router = APIRouter()


@router.post("/returns", response_model=ReturnAgentResponse)
async def run_returns_agent(
    body: ReturnAgentRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    returns_graph=Depends(get_returns_graph),
    audit: AuditService = Depends(get_audit_service),
):
    """
    Agent #3: Returns & Refund Policy Agent.
    Checks return window eligibility, explains store return/refund policy, and initiates return/replacement requests.
    """
    thread_id = body.thread_id or f"return_{uuid.uuid4().hex[:12]}"
    config = {"configurable": {"thread_id": f"returns_agent:{user.organization_id}:{user.id}:{thread_id}"}}

    try:
        snapshot = await returns_graph.aget_state(config)
        has_interrupt = bool(snapshot and getattr(snapshot, "next", None))
    except Exception:
        has_interrupt = False

    try:
        if has_interrupt:
            resume_payload = {**body.clarifications}
            if body.confirm is not None:
                resume_payload["confirmed"] = body.confirm
            elif "yes" in body.query.lower() or "confirm" in body.query.lower():
                resume_payload["confirmed"] = True
            elif "no" in body.query.lower() or "abort" in body.query.lower():
                resume_payload["confirmed"] = False
            elif not resume_payload:
                resume_payload = {"order_number": body.query}
            result = await run_graph("shopsphere-returns", user, thread_id, returns_graph, Command(resume=resume_payload), config=config)
        else:
            clarifs = dict(body.clarifications)
            if body.confirm is not None:
                clarifs["confirmed"] = body.confirm
            initial_state = {
                "messages": [HumanMessage(content=body.query)],
                "organization_id": str(user.organization_id),
                "user_id": str(user.id),
                "thread_id": thread_id,
                "user_query": body.query,
                "clarifications": clarifs,
                "workflow_status": "running",
            }
            result = await run_graph("shopsphere-returns", user, thread_id, returns_graph, initial_state, config=config)
    except LLMQuotaExceededError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except (LLMConfigurationError, LLMProviderError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Returns agent failed: {exc}") from exc

    interrupts = result.get("__interrupt__", [])
    if interrupts:
        intr = interrupts[0].value
        intr_type = intr.get("type", "clarification_needed")
        q_text = intr.get("question") or "Please share your order number or confirm."
        return ReturnAgentResponse(
            thread_id=thread_id,
            status="awaiting_confirmation" if intr_type == "confirmation_required" else "awaiting_clarification",
            eligibility_status=intr_type,
            reply=q_text,
            parsed_query=result.get("parsed_query", {}),
            clarifying_question=q_text,
        )

    await audit.record(
        db=db,
        organization_id=user.organization_id,
        actor_id=user.id,
        action="returns_agent_query",
        entity_type="return_request",
        details={
            "thread_id": thread_id,
            "eligibility_status": result.get("eligibility_status"),
        },
    )

    return ReturnAgentResponse(
        thread_id=thread_id,
        status=result.get("workflow_status", "resolved"),
        eligibility_status=result.get("eligibility_status", "policy_answered"),
        reply=result.get("final_reply", ""),
        parsed_query=result.get("parsed_query", {}),
        order=result.get("order"),
        return_record=result.get("return_record"),
        policy_summary=result.get("policy_summary", {}),
        follow_up_suggestions=result.get("follow_up_suggestions", []),
    )
