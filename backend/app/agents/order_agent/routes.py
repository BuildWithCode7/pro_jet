import uuid
from fastapi import APIRouter, Depends, HTTPException
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.order_agent.schemas import OrderAgentRequest, OrderAgentResponse
from app.database import get_db
from app.services.tracing import run_graph
from app.dependencies import get_audit_service, get_current_user, get_order_graph
from app.llm.base import LLMConfigurationError, LLMProviderError, LLMQuotaExceededError
from app.models.user import User
from app.services.audit import AuditService

router = APIRouter()


@router.post("/orders", response_model=OrderAgentResponse)
async def run_order_agent(
    body: OrderAgentRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    order_graph=Depends(get_order_graph),
    audit: AuditService = Depends(get_audit_service),
):
    """
    Agent #2: Order Tracking & Cancellation Agent.
    Tracks live shipments (ORD-...), lists recent orders, and cancels eligible orders with HITL confirmation.
    """
    thread_id = body.thread_id or f"order_{uuid.uuid4().hex[:12]}"
    config = {"configurable": {"thread_id": f"order_agent:{user.organization_id}:{user.id}:{thread_id}"}}

    try:
        snapshot = await order_graph.aget_state(config)
        has_interrupt = bool(snapshot and getattr(snapshot, "next", None))
    except Exception:
        has_interrupt = False

    try:
        if has_interrupt:
            resume_payload = {**body.clarifications}
            if body.confirm is not None:
                resume_payload["confirmed"] = body.confirm
            elif body.query.strip().lower() in {"yes", "confirm", "confirm cancellation"}:
                resume_payload["confirmed"] = True
            elif "no" in body.query.lower() or "abort" in body.query.lower():
                resume_payload["confirmed"] = False
            elif not resume_payload:
                resume_payload = {"order_number": body.query}
            result = await run_graph("shopsphere-order", user, thread_id, order_graph, Command(resume=resume_payload), config=config)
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
            result = await run_graph("shopsphere-order", user, thread_id, order_graph, initial_state, config=config)
    except LLMQuotaExceededError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except (LLMConfigurationError, LLMProviderError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Order agent failed: {exc}") from exc

    interrupts = result.get("__interrupt__", [])
    if interrupts:
        intr = interrupts[0].value
        intr_type = intr.get("type", "clarification_needed")
        q_text = intr.get("question") or "Please confirm or share your order number."
        return OrderAgentResponse(
            thread_id=thread_id,
            status="awaiting_confirmation" if intr_type == "confirmation_required" else "awaiting_clarification",
            action_taken=intr_type,
            reply=q_text,
            parsed_query=result.get("parsed_query", {}),
            clarifying_question=q_text,
        )

    await audit.record(
        db=db,
        organization_id=user.organization_id,
        actor_id=user.id,
        action="order_agent_query",
        entity_type="order",
        details={
            "thread_id": thread_id,
            "action_taken": result.get("action_taken"),
        },
    )

    return OrderAgentResponse(
        thread_id=thread_id,
        status=result.get("workflow_status", "resolved"),
        action_taken=result.get("action_taken", "tracked"),
        reply=result.get("final_reply", ""),
        parsed_query=result.get("parsed_query", {}),
        order=result.get("order"),
        orders=result.get("orders", []),
        follow_up_suggestions=result.get("follow_up_suggestions", []),
    )
