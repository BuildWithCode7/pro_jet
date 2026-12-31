import uuid
from datetime import datetime, timezone
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from langgraph.types import Command
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.support import (
    AgentDecisionRequest,
    ChatRequest,
    ChatResponse,
    SupportAnalyticsOut,
    TicketCreateRequest,
    TicketDetailOut,
    TicketOut,
    TicketReplyRequest,
)
from app.database import get_db
from app.services.tracing import run_graph
from app.dependencies import (
    get_audit_service,
    get_current_user,
    get_support_graph,
    require_role,
)
from app.llm.base import LLMConfigurationError, LLMProviderError, LLMQuotaExceededError
from app.models.support import SupportTicket, TicketMessage
from app.models.user import User
from app.services.audit import AuditService
from app.services.versioning import calculate_content_hash

router = APIRouter()


async def _run_support_turn(
    db: AsyncSession,
    support_graph,
    user: User,
    ticket: SupportTicket,
    customer_message: str,
    clarifications: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute or resume the Customer Support LangGraph workflow for a ticket turn."""
    if ticket.status == "awaiting_clarification" and ticket.thread_id:
        config = {"configurable": {"thread_id": ticket.thread_id}}
        snapshot = await support_graph.aget_state(config)
        if not snapshot.next:
            # A development server restart can clear the in-memory checkpoint.
            # Start a fresh turn without assuming authorization from the lost turn.
            ticket.thread_id = None
            if ticket.category == "order_tracking":
                from app.agents.order_agent.commands import order_command
                command = order_command(customer_message)
                if command and command.order_number:
                    customer_message = command.order_number
            return await _run_support_turn(db, support_graph, user, ticket, customer_message)
        resume_payload = clarifications if clarifications else {"customer_details": customer_message}
        try:
            result = await run_graph("shopsphere-support", user, ticket.id, support_graph, Command(resume=resume_payload), config=config)
        except LLMQuotaExceededError as exc:
            raise HTTPException(status_code=429, detail=str(exc)) from exc
        except (LLMConfigurationError, LLMProviderError) as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return result

    new_chat = not ticket.thread_id and ticket.channel == "chat_widget" and not clarifications and ticket.status == "open"
    thread_id = f"support_{ticket.id}_{uuid.uuid4().hex[:8]}"
    ticket.thread_id = thread_id
    await db.commit()

    config = {"configurable": {"thread_id": thread_id}}
    initial_state = {
        "new_chat": new_chat,
        "organization_id": str(user.organization_id),
        "user_id": str(user.id),
        "ticket_id": str(ticket.id),
        "thread_id": thread_id,
        "customer_email": ticket.customer_email,
        "subject": ticket.subject,
        "channel": ticket.channel,
        "customer_message": customer_message,
        "clarifications": clarifications or {},
        "review_attempts": 0,
        "workflow_status": "running",
    }

    try:
        if ticket.category == "product_search" and ticket.customer_id == user.id:
            previous = ticket.triage_metadata or {}
            initial_state["search_parsed_query"] = previous.get("last_search") or {}
            if (previous.get("offered_cheapest") and initial_state["search_parsed_query"]
                    and customer_message.strip().lower() in {"yes", "yes please", "sure", "ok"}):
                initial_state["customer_message"] = "show the cheapest options"
        if ticket.category in {"order_tracking", "returns_refund"} and ticket.customer_id == user.id:
            reference = (ticket.triage_metadata or {}).get("last_order")
            if reference:
                from app.agents.order_agent.commands import order_followup
                initial_state["customer_message"] = order_followup(customer_message, reference)
        result = await run_graph("shopsphere-support", user, ticket.id, support_graph, initial_state, config=config)
    except LLMQuotaExceededError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except (LLMConfigurationError, LLMProviderError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Support workflow failed: {exc}") from exc

    return result


def _build_chat_response(ticket: SupportTicket, result: dict[str, Any]) -> ChatResponse:
    interrupts = result.get("__interrupt__", [])
    if interrupts:
        intr = interrupts[0].value
        intr_type = intr.get("type")
        if intr_type == "clarification_needed":
            questions = intr.get("questions", [])
            q_text = " ".join(questions) if questions else intr.get("message", "Could you provide more details?")
            return ChatResponse(
                ticket_id=ticket.id,
                thread_id=ticket.thread_id,
                status="awaiting_clarification",
                reply=q_text,
                clarifying_questions=questions,
                citations=[],
                requires_escalation=False,
                category=result.get("category", ticket.category),
                priority=result.get("priority", ticket.priority),
                sentiment=result.get("sentiment", ticket.sentiment),
            )
        if intr_type == "agent_approval":
            reason = intr.get("escalation_reason") or "A support specialist is reviewing your request."
            return ChatResponse(
                ticket_id=ticket.id,
                thread_id=ticket.thread_id,
                status="escalated" if ticket.requires_escalation else "pending_agent_review",
                reply=(
                    f"I have created Support Ticket #{str(ticket.id)[:8]} and prepared a draft response "
                    f"for our specialist team to verify and approve before sending. ({reason})"
                ),
                citations=intr.get("citations", []),
                requires_escalation=True,
                escalation_reason=reason,
                category=result.get("category", ticket.category),
                priority=result.get("priority", ticket.priority),
                sentiment=result.get("sentiment", ticket.sentiment),
            )

    return ChatResponse(
        ticket_id=ticket.id,
        thread_id=ticket.thread_id,
        status=result.get("workflow_status", ticket.status),
        reply=result.get("final_reply") or result.get("draft_reply", ""),
        citations=result.get("citations", []),
        matched_products=result.get("matched_products", []),
        search_parsed_query=result.get("search_parsed_query", {}),
        order_info=result.get("order_info"),
        return_info=result.get("return_info"),
        requires_escalation=bool(result.get("escalation_required", False)),
        escalation_reason=result.get("escalation_reason"),
        category=result.get("category", ticket.category),
        priority=result.get("priority", ticket.priority),
        sentiment=result.get("sentiment", ticket.sentiment),
    )


@router.post("/chat", response_model=ChatResponse)
async def support_chat_turn(
    body: ChatRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    support_graph=Depends(get_support_graph),
    audit: AuditService = Depends(get_audit_service),
):
    """Customer-facing live chat widget endpoint (creates or continues a governed ticket)."""
    from app.tools.arxiv import parse_command, research_turn, ResearchError
    command = parse_command(body.message)
    if command:
        try:
            result = await research_turn(user, *command, session=body.ticket_id)
        except (ValueError, ResearchError) as exc:
            result = {"reply": str(exc), "papers": []}
        return ChatResponse(ticket_id=body.ticket_id, status="research", category="research", **result)

    ticket: SupportTicket | None = None
    if body.ticket_id:
        res = await db.execute(
            select(SupportTicket).where(
                SupportTicket.id == body.ticket_id,
                SupportTicket.organization_id == user.organization_id,
            )
        )
        ticket = res.scalar_one_or_none()
        if not ticket:
            raise HTTPException(status_code=404, detail="Ticket not found")
    else:
        ticket = SupportTicket(
            organization_id=user.organization_id,
            customer_id=user.id,
            customer_email=body.customer_email,
            customer_name=body.customer_name,
            subject=body.subject or body.message[:80],
            channel="chat_widget",
            status="open",
        )
        db.add(ticket)
        await db.flush()

    cust_msg = TicketMessage(
        organization_id=user.organization_id,
        ticket_id=ticket.id,
        sender_type="customer",
        sender_id=user.id,
        content=body.message,
        content_hash=calculate_content_hash({"message": body.message}),
        is_approved=True,
    )
    db.add(cust_msg)
    await db.commit()
    await db.refresh(ticket)

    await audit.record(
        db=db,
        organization_id=user.organization_id,
        actor_id=user.id,
        action="support_customer_message",
        entity_type="support_ticket",
        entity_id=ticket.id,
        details={"channel": ticket.channel, "char_count": len(body.message)},
    )

    result = await _run_support_turn(db, support_graph, user, ticket, body.message)
    await db.refresh(ticket)
    return _build_chat_response(ticket, result)


@router.post("/tickets", response_model=TicketDetailOut)
async def create_ticket(
    body: TicketCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    support_graph=Depends(get_support_graph),
    audit: AuditService = Depends(get_audit_service),
):
    """Create a support ticket and run triage, KB retrieval, grounded drafting, and review."""
    ticket = SupportTicket(
        organization_id=user.organization_id,
        customer_id=user.id,
        customer_email=body.customer_email,
        customer_name=body.customer_name,
        subject=body.subject,
        channel=body.channel,
        status="open",
    )
    db.add(ticket)
    await db.flush()

    cust_msg = TicketMessage(
        organization_id=user.organization_id,
        ticket_id=ticket.id,
        sender_type="customer",
        sender_id=user.id,
        content=body.message,
        content_hash=calculate_content_hash({"message": body.message}),
        is_approved=True,
    )
    db.add(cust_msg)
    await db.commit()
    await db.refresh(ticket)

    await audit.record(
        db=db,
        organization_id=user.organization_id,
        actor_id=user.id,
        action="support_ticket_created",
        entity_type="support_ticket",
        entity_id=ticket.id,
        details={"channel": body.channel},
    )

    await _run_support_turn(db, support_graph, user, ticket, body.message)

    res = await db.execute(
        select(SupportTicket)
        .options(selectinload(SupportTicket.messages))
        .where(SupportTicket.id == ticket.id)
    )
    return res.scalar_one()


@router.get("/tickets", response_model=list[TicketOut])
async def list_tickets(
    status_filter: str | None = Query(None, alias="status"),
    priority: str | None = None,
    category: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List support tickets for the Agent Support Inbox."""
    query = select(SupportTicket).where(SupportTicket.organization_id == user.organization_id)
    if status_filter:
        query = query.where(SupportTicket.status == status_filter)
    if priority:
        query = query.where(SupportTicket.priority == priority)
    if category:
        query = query.where(SupportTicket.category == category)
    query = query.order_by(SupportTicket.created_at.desc())
    res = await db.execute(query)
    return res.scalars().all()


@router.get("/tickets/{ticket_id}", response_model=TicketDetailOut)
async def get_ticket(
    ticket_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(SupportTicket)
        .options(selectinload(SupportTicket.messages))
        .where(
            SupportTicket.id == ticket_id,
            SupportTicket.organization_id == user.organization_id,
        )
    )
    ticket = res.scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


@router.post("/tickets/{ticket_id}/reply", response_model=ChatResponse)
async def customer_ticket_reply(
    ticket_id: uuid.UUID,
    body: TicketReplyRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    support_graph=Depends(get_support_graph),
):
    """Customer follow-up or clarification answer on an existing support ticket."""
    res = await db.execute(
        select(SupportTicket).where(
            SupportTicket.id == ticket_id,
            SupportTicket.organization_id == user.organization_id,
        )
    )
    ticket = res.scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    cust_msg = TicketMessage(
        organization_id=user.organization_id,
        ticket_id=ticket.id,
        sender_type="customer",
        sender_id=user.id,
        content=body.message,
        content_hash=calculate_content_hash({"message": body.message}),
        is_approved=True,
    )
    db.add(cust_msg)
    await db.commit()

    result = await _run_support_turn(
        db, support_graph, user, ticket, body.message, clarifications=body.clarifications
    )
    await db.refresh(ticket)
    return _build_chat_response(ticket, result)


@router.post("/tickets/{ticket_id}/agent-decision", response_model=TicketDetailOut)
async def agent_decision(
    ticket_id: uuid.UUID,
    body: AgentDecisionRequest,
    user: User = Depends(require_role(["reviewer", "approver", "admin"])),
    db: AsyncSession = Depends(get_db),
    support_graph=Depends(get_support_graph),
    audit: AuditService = Depends(get_audit_service),
):
    """
    Authorized human support agent reviews, optionally edits, and approves/rejects
    a drafted reply bound to its SHA-256 content hash.
    """
    res = await db.execute(
        select(SupportTicket)
        .options(selectinload(SupportTicket.messages))
        .where(
            SupportTicket.id == ticket_id,
            SupportTicket.organization_id == user.organization_id,
        )
    )
    ticket = res.scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    if not ticket.current_reply_hash or ticket.current_reply_hash != body.reply_hash:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Reply hash mismatch. Expected {ticket.current_reply_hash}, got {body.reply_hash}",
        )

    resumed_via_graph = False
    if ticket.thread_id:
        try:
            config = {"configurable": {"thread_id": ticket.thread_id}}
            snap = await support_graph.aget_state(config)
            if snap and snap.next:
                await run_graph("shopsphere-support", user, ticket.id, support_graph,
                    Command(resume={
                        "approved": body.approved,
                        "reply_hash": body.reply_hash,
                        "edited_reply": body.edited_reply,
                        "agent_id": str(user.id),
                        "comments": body.comments or "",
                    }),
                    config=config,
                )
                resumed_via_graph = True
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except Exception:
            resumed_via_graph = False

    if not resumed_via_graph:
        # Fallback if thread was started in another worker/restart: apply hash-verified decision directly
        draft_msg = None
        for m in reversed(ticket.messages):
            if m.sender_type == "bot_draft" and m.content_hash == body.reply_hash:
                draft_msg = m
                break
        if body.approved:
            final_text = body.edited_reply.strip() if body.edited_reply and body.edited_reply.strip() else (draft_msg.content if draft_msg else "")
            final_hash = calculate_content_hash({
                "reply_text": final_text,
                "citations": draft_msg.citations if draft_msg else [],
            })
            if draft_msg:
                draft_msg.content = final_text
                draft_msg.content_hash = final_hash
                draft_msg.sender_type = "human_agent"
                draft_msg.sender_id = user.id
                draft_msg.is_approved = True
                draft_msg.approved_by = user.id
                draft_msg.approved_at = datetime.now(timezone.utc)
            ticket.status = "resolved"
            ticket.current_reply_hash = final_hash
            ticket.assigned_agent_id = user.id
        else:
            ticket.status = "escalated"

        await db.commit()
        await audit.record(
            db=db,
            organization_id=user.organization_id,
            actor_id=user.id,
            action="support_agent_decision",
            entity_type="support_ticket",
            entity_id=ticket.id,
            details={"approved": body.approved, "reply_hash": body.reply_hash, "comments": body.comments},
        )

    res2 = await db.execute(
        select(SupportTicket)
        .options(selectinload(SupportTicket.messages))
        .where(SupportTicket.id == ticket.id)
    )
    return res2.scalar_one()


@router.get("/analytics", response_model=SupportAnalyticsOut)
async def support_analytics(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(SupportTicket).where(SupportTicket.organization_id == user.organization_id)
    )
    tickets = res.scalars().all()

    by_category: dict[str, int] = {}
    by_priority: dict[str, int] = {}
    auto_resolved = 0
    escalated_or_pending = 0
    awaiting_clarification = 0

    for t in tickets:
        by_category[t.category] = by_category.get(t.category, 0) + 1
        by_priority[t.priority] = by_priority.get(t.priority, 0) + 1
        if t.status == "resolved" and not t.requires_escalation:
            auto_resolved += 1
        elif t.status in ("escalated", "pending_agent_review"):
            escalated_or_pending += 1
        elif t.status == "awaiting_clarification":
            awaiting_clarification += 1

    return SupportAnalyticsOut(
        total_tickets=len(tickets),
        auto_resolved=auto_resolved,
        escalated_or_pending=escalated_or_pending,
        awaiting_clarification=awaiting_clarification,
        by_category=by_category,
        by_priority=by_priority,
    )
