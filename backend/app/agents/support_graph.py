import re
import uuid
from datetime import datetime, timezone
from typing import Any
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from sqlalchemy import select

from app.agents.support_nodes import SupportNodes
from app.agents.support_routing import (
    route_after_agent_gate,
    route_after_save_draft,
    route_after_support_review,
    route_after_triage,
)
from app.agents.support_state import SupportState
from app.models.support import SupportTicket, TicketMessage
from app.services.audit import AuditService
from app.services.versioning import calculate_content_hash


def build_support_graph(
    nodes: SupportNodes,
    audit_service: AuditService,
    checkpointer=None,
):
    """
    Constructs the LangGraph Customer Support Bot workflow:
    triage -> (ask_clarification | retrieve_kb) -> draft_reply -> review_reply
    -> save_draft -> (send_reply | human_agent_gate -> (send_reply | escalated_unresolved))
    """
    builder = StateGraph(SupportState)

    async def triage(state: SupportState) -> dict[str, Any]:
        return await nodes.triage_node(state)

    async def ask_clarification(state: SupportState) -> dict[str, Any]:
        ticket_uuid = uuid.UUID(str(state["ticket_id"]))
        res = await nodes.db.execute(select(SupportTicket).where(SupportTicket.id == ticket_uuid))
        ticket = res.scalar_one_or_none()
        if ticket:
            ticket.status = "awaiting_clarification"
            ticket.category = state.get("category", ticket.category)
            ticket.priority = state.get("priority", ticket.priority)
            ticket.sentiment = state.get("sentiment", ticket.sentiment)
            ticket.triage_metadata = state.get("triage", {})
            await nodes.db.commit()

        answers = interrupt({
            "type": "clarification_needed",
            "ticket_id": state["ticket_id"],
            "questions": state.get("clarifying_questions", []),
            "message": "Please provide a bit more detail so I can help accurately.",
        })
        parsed = answers if isinstance(answers, dict) else {"details": str(answers)}
        merged = {**(state.get("clarifications") or {}), **parsed}
        return {
            "clarifications": merged,
            "clarifying_questions": [],
        }

    async def search_catalog(state: SupportState) -> dict[str, Any]:
        """Run the Product Search Agent and persist a verified storefront response."""
        res_state = await nodes.search_catalog_node(state)
        org_uuid = uuid.UUID(str(state["organization_id"]))
        ticket_uuid = uuid.UUID(str(state["ticket_id"]))
        reply_text = res_state.get("final_reply", "")
        r_hash = calculate_content_hash({"reply_text": reply_text, "matched_products": [p.get("sku") for p in res_state.get("matched_products", [])]})

        msg = TicketMessage(
            organization_id=org_uuid,
            ticket_id=ticket_uuid,
            sender_type="bot_sent",
            content=reply_text,
            content_hash=r_hash,
            citations=[],
            review_report={"search_parsed_query": res_state.get("search_parsed_query", {})},
            is_approved=True,
            approved_at=datetime.now(timezone.utc),
        )
        nodes.db.add(msg)

        res_t = await nodes.db.execute(select(SupportTicket).where(SupportTicket.id == ticket_uuid))
        ticket = res_t.scalar_one_or_none()
        if ticket:
            ticket.category = "product_search"
            ticket.priority = state.get("priority", "low")
            ticket.sentiment = state.get("sentiment", "neutral")
            ticket.requires_escalation = False
            ticket.status = "resolved"
            ticket.current_reply_hash = r_hash
            ticket.triage_metadata = {
                **(state.get("triage") or {}),
                "matched_count": len(res_state.get("matched_products", [])),
                "last_search": res_state.get("search_parsed_query", {}),
                "offered_cheapest": "Show the cheapest options" in (res_state.get("suggested_actions") or []),
            }

        await nodes.db.commit()
        await audit_service.record(
            db=nodes.db,
            organization_id=org_uuid,
            action="support_product_search",
            entity_type="support_ticket",
            entity_id=ticket_uuid,
            details={"matched_count": len(res_state.get("matched_products", []))},
        )
        return {
            **res_state,
            "reply_hash": r_hash,
            "workflow_status": "resolved",
        }

    async def _run_delegate(state: SupportState, mode: str) -> dict[str, Any]:
        """Persist and audit direct answers using the same ticket lifecycle."""
        if mode == "greeting":
            res_state = {"final_reply": "Hi! I can help you find products, track orders or start a return. What do you need?"}
        elif mode == "order_tracking":
            res_state = await nodes.order_support_node(state)
        else:
            res_state = await nodes.returns_support_node(state)
        org_uuid = uuid.UUID(str(state["organization_id"]))
        ticket_uuid = uuid.UUID(str(state["ticket_id"]))
        reply_text = res_state.get("final_reply", "")
        r_hash = calculate_content_hash({"reply_text": reply_text, "mode": mode})

        nodes.db.add(
            TicketMessage(
                organization_id=org_uuid,
                ticket_id=ticket_uuid,
                sender_type="bot_sent",
                content=reply_text,
                content_hash=r_hash,
                citations=[],
                review_report={"delegate_agent": mode},
                is_approved=True,
                approved_at=datetime.now(timezone.utc),
            )
        )
        res_t = await nodes.db.execute(select(SupportTicket).where(SupportTicket.id == ticket_uuid))
        ticket = res_t.scalar_one_or_none()
        if ticket:
            ticket.category = mode
            if mode in {"order_tracking", "returns_refund"}:
                # Carry only a verified, single-order lookup across turns.
                order = res_state.get("order_info") or {}
                ticket.triage_metadata = {"last_order": order.get("order_number")}
            ticket.priority = state.get("priority", "low")
            ticket.sentiment = state.get("sentiment", "neutral")
            ticket.requires_escalation = False
            ticket.status = "resolved"
            ticket.current_reply_hash = r_hash
        await nodes.db.commit()
        await audit_service.record(
            db=nodes.db,
            organization_id=org_uuid,
            action=f"support_{mode}",
            entity_type="support_ticket",
            entity_id=ticket_uuid,
            details={"delegate_agent": mode},
        )
        return {**res_state, "reply_hash": r_hash, "workflow_status": "resolved"}

    async def order_lookup(state: SupportState) -> dict[str, Any]:
        return await _run_delegate(state, "order_tracking")

    async def returns_lookup(state: SupportState) -> dict[str, Any]:
        return await _run_delegate(state, "returns_refund")

    async def retrieve_kb(state: SupportState) -> dict[str, Any]:
        return await nodes.retrieve_kb_node(state)

    async def draft_reply(state: SupportState) -> dict[str, Any]:
        return await nodes.draft_reply_node(state)

    async def review_reply(state: SupportState) -> dict[str, Any]:
        return await nodes.review_reply_node(state)

    async def save_draft(state: SupportState) -> dict[str, Any]:
        """Persist immutable draft TicketMessage before auto-send or human agent gate."""
        org_uuid = uuid.UUID(str(state["organization_id"]))
        ticket_uuid = uuid.UUID(str(state["ticket_id"]))

        msg = TicketMessage(
            organization_id=org_uuid,
            ticket_id=ticket_uuid,
            sender_type="bot_draft",
            content=state["draft_reply"],
            content_hash=state["reply_hash"],
            citations=state.get("citations", []),
            review_report=state.get("review_report", {}),
            is_approved=False,
        )
        nodes.db.add(msg)

        res = await nodes.db.execute(select(SupportTicket).where(SupportTicket.id == ticket_uuid))
        ticket = res.scalar_one_or_none()
        if ticket:
            ticket.category = state.get("category", ticket.category)
            ticket.priority = state.get("priority", ticket.priority)
            ticket.sentiment = state.get("sentiment", ticket.sentiment)
            ticket.requires_escalation = bool(state.get("escalation_required", False))
            ticket.escalation_reason = state.get("escalation_reason")
            ticket.current_reply_hash = state["reply_hash"]
            ticket.triage_metadata = {
                **(state.get("triage") or {}),
                "confidence_score": state.get("confidence_score", 0),
                "suggested_actions": state.get("suggested_actions", []),
            }
            ticket.status = (
                "open"
                if state.get("auto_send_allowed")
                else ("escalated" if state.get("escalation_required") else "pending_agent_review")
            )

        await nodes.db.commit()
        await nodes.db.refresh(msg)

        await audit_service.record(
            db=nodes.db,
            organization_id=org_uuid,
            action="support_draft_created",
            entity_type="support_ticket",
            entity_id=ticket_uuid,
            details={
                "draft_message_id": str(msg.id),
                "reply_hash": state["reply_hash"],
                "auto_send_allowed": state.get("auto_send_allowed", False),
                "escalation_required": state.get("escalation_required", False),
            },
        )
        return {
            "draft_message_id": str(msg.id),
            "workflow_status": "draft_saved",
        }

    async def human_agent_gate(state: SupportState) -> dict[str, Any]:
        """Interrupt execution for human support agent review & hash-bound approval."""
        decision = interrupt({
            "type": "agent_approval",
            "ticket_id": state["ticket_id"],
            "draft_message_id": state.get("draft_message_id"),
            "reply_hash": state["reply_hash"],
            "draft_reply": state["draft_reply"],
            "category": state.get("category"),
            "priority": state.get("priority"),
            "escalation_reason": state.get("escalation_reason"),
            "review_report": state.get("review_report", {}),
            "citations": state.get("citations", []),
            "message": "Human support agent approval required before sending reply.",
        })

        if not isinstance(decision, dict):
            raise ValueError("Agent decision payload must be a dictionary.")

        if decision.get("reply_hash") != state["reply_hash"]:
            raise ValueError(
                f"Reply hash mismatch! Expected {state['reply_hash']}, got {decision.get('reply_hash')}"
            )

        approved = decision.get("approved") is True
        edited_reply = decision.get("edited_reply")
        agent_id = decision.get("agent_id")

        final_reply = edited_reply.strip() if isinstance(edited_reply, str) and edited_reply.strip() else state["draft_reply"]
        final_hash = (
            calculate_content_hash({"reply_text": final_reply, "citations": state.get("citations", [])})
            if edited_reply
            else state["reply_hash"]
        )

        return {
            "agent_decision": {
                "approved": approved,
                "agent_id": agent_id,
                "edited": bool(edited_reply),
                "comments": decision.get("comments", ""),
            },
            "draft_reply": final_reply,
            "reply_hash": final_hash,
            "approved_reply_hash": final_hash if approved else "",
            "workflow_status": "agent_approved" if approved else "agent_rejected",
        }

    async def send_reply(state: SupportState) -> dict[str, Any]:
        """Publish verified auto-reply or human-approved reply to the customer thread."""
        org_uuid = uuid.UUID(str(state["organization_id"]))
        ticket_uuid = uuid.UUID(str(state["ticket_id"]))
        draft_msg_uuid = uuid.UUID(str(state["draft_message_id"]))

        auto_sent = state.get("auto_send_allowed") is True
        agent_dec = state.get("agent_decision") or {}
        if not auto_sent and agent_dec.get("approved") is not True:
            raise PermissionError("Cannot send escalated reply without authorized agent approval.")

        res_m = await nodes.db.execute(select(TicketMessage).where(TicketMessage.id == draft_msg_uuid))
        msg = res_m.scalar_one_or_none()
        if msg:
            msg.content = state["draft_reply"]
            msg.content_hash = state["reply_hash"]
            msg.sender_type = "bot_sent" if auto_sent else "human_agent"
            msg.is_approved = True
            msg.approved_at = datetime.now(timezone.utc)
            if agent_dec.get("agent_id"):
                msg.approved_by = uuid.UUID(str(agent_dec["agent_id"]))
                msg.sender_id = uuid.UUID(str(agent_dec["agent_id"]))

        res_t = await nodes.db.execute(select(SupportTicket).where(SupportTicket.id == ticket_uuid))
        ticket = res_t.scalar_one_or_none()
        if ticket:
            ticket.status = "resolved"
            ticket.current_reply_hash = state["reply_hash"]
            if agent_dec.get("agent_id"):
                ticket.assigned_agent_id = uuid.UUID(str(agent_dec["agent_id"]))

        await nodes.db.commit()

        await audit_service.record(
            db=nodes.db,
            organization_id=org_uuid,
            actor_id=agent_dec.get("agent_id") or state.get("user_id"),
            action="support_reply_sent",
            entity_type="support_ticket",
            entity_id=ticket_uuid,
            details={
                "auto_sent": auto_sent,
                "edited_by_agent": bool(agent_dec.get("edited")),
                "reply_hash": state["reply_hash"],
            },
        )
        return {
            "final_reply": state["draft_reply"],
            "workflow_status": "resolved",
        }

    async def escalated_unresolved(state: SupportState) -> dict[str, Any]:
        ticket_uuid = uuid.UUID(str(state["ticket_id"]))
        res_t = await nodes.db.execute(select(SupportTicket).where(SupportTicket.id == ticket_uuid))
        ticket = res_t.scalar_one_or_none()
        if ticket:
            ticket.status = "escalated"
            await nodes.db.commit()
        return {"workflow_status": "escalated"}

    builder.add_node("triage", triage)
    builder.add_node("ask_clarification", ask_clarification)
    builder.add_node("search_catalog", search_catalog)
    builder.add_node("order_lookup", order_lookup)
    builder.add_node("returns_lookup", returns_lookup)
    builder.add_node("retrieve_kb", retrieve_kb)
    builder.add_node("draft_reply", draft_reply)
    builder.add_node("review_reply", review_reply)
    builder.add_node("save_draft", save_draft)
    builder.add_node("human_agent_gate", human_agent_gate)
    builder.add_node("send_reply", send_reply)
    builder.add_node("escalated_unresolved", escalated_unresolved)

    async def greeting(state: SupportState):
        return await _run_delegate(state, "greeting")

    def first_step(state: SupportState):
        if state.get("new_chat") and re.fullmatch(
            r"(?:hi|hello|hey|namaste|good (?:morning|evening|afternoon))(?: there)?[!?. ]*",
            state["customer_message"].strip(), re.I,
        ):
            return "greeting"
        return "triage"

    builder.add_node("greeting", greeting)
    builder.add_conditional_edges(START, first_step, ["greeting", "triage"])
    builder.add_edge("greeting", END)
    builder.add_conditional_edges(
        "triage",
        route_after_triage,
        {
            "ask_clarification": "ask_clarification",
            "search_catalog": "search_catalog",
            "order_lookup": "order_lookup",
            "returns_lookup": "returns_lookup",
            "retrieve_kb": "retrieve_kb",
        },
    )
    builder.add_edge("ask_clarification", "triage")
    builder.add_edge("search_catalog", END)
    builder.add_edge("order_lookup", END)
    builder.add_edge("returns_lookup", END)
    builder.add_edge("retrieve_kb", "draft_reply")
    builder.add_edge("draft_reply", "review_reply")
    builder.add_conditional_edges(
        "review_reply",
        route_after_support_review,
        {"draft_reply": "draft_reply", "save_draft": "save_draft"},
    )
    builder.add_conditional_edges(
        "save_draft",
        route_after_save_draft,
        {"send_reply": "send_reply", "human_agent_gate": "human_agent_gate"},
    )
    builder.add_conditional_edges(
        "human_agent_gate",
        route_after_agent_gate,
        {"send_reply": "send_reply", "escalated_unresolved": "escalated_unresolved"},
    )
    builder.add_edge("send_reply", END)
    builder.add_edge("escalated_unresolved", END)

    if checkpointer is not None:
        return builder.compile(checkpointer=checkpointer)
    return builder.compile()
