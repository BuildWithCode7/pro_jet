import json
import time
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.tracing import step
from app.agents.order_agent.order_service import (
    cancel_order_record,
    find_order,
    list_customer_orders,
    serialize_order,
)
from app.agents.order_agent.schemas import OrderAgentAnswer, OrderQuery
from app.llm.base import LLMService
from app.services.observability import observability


PARSE_ORDER_PROMPT = """Extract order tracking or cancellation intent from the customer's message.

Rules:
- Set `intent` to:
  - "cancel": customer wants to cancel an order
  - "list": customer wants to see all/recent orders
  - "track": customer wants status, delivery ETA, or carrier tracking for an order
- Extract `order_number` if present (e.g. ORD-2026-1003).
- Extract `customer_email` if present.
- Extract `cancel_reason` if customer states why they want to cancel.
- Set `confirmed=true` ONLY if customer explicitly says confirm / yes / proceed.
- Set `needs_clarification=true` if intent is "track" or "cancel" AND both order_number and customer_email are missing.

CLARIFICATIONS: {clarifications_json}
USER_QUERY:
{user_query}
"""

COMPOSE_ORDER_PROMPT = """You are the ShopSphere Order Tracking & Cancellation Agent.
Summarize clearly what happened using ONLY the real order data below. Never invent tracking numbers, statuses, or amounts.

USER_QUERY: {user_query}
ACTION_TAKEN: {action_taken}
ORDER_DATA:
{order_json}
ORDERS_LIST:
{orders_json}
"""


def _extract_query(state: dict[str, Any]) -> str:
    if state.get("user_query"):
        return str(state["user_query"])
    for msg in reversed(state.get("messages") or []):
        if isinstance(msg, HumanMessage):
            return str(msg.content)
    return ""


class OrderNodes:
    """Three-step LangGraph nodes for Agent #2: Parse -> Check/Confirm/Cancel -> Compose Reply."""

    def __init__(self, db: AsyncSession, llm: LLMService):
        self.db = db
        self.llm = llm

    @step("parse-query", "span")
    async def parse_query_node(self, state: dict[str, Any]) -> dict[str, Any]:
        start = time.perf_counter()
        clarifications = state.get("clarifications") or {}
        user_query = _extract_query(state)

        prompt = PARSE_ORDER_PROMPT.format(
            clarifications_json=json.dumps(clarifications),
            user_query=user_query,
        )
        parsed = await self.llm.generate_structured(prompt, OrderQuery)

        if clarifications.get("confirmed") is True:
            parsed.confirmed = True

        clar_q = None if clarifications else (parsed.clarifying_question if parsed.needs_clarification else None)
        observability.log_workflow_step(
            step="order_parse_query",
            thread_id=state.get("thread_id"),
            duration_ms=(time.perf_counter() - start) * 1000,
            metadata={"intent": parsed.intent, "order_number": parsed.order_number},
        )
        return {
            "user_query": user_query,
            "parsed_query": parsed.model_dump(),
            "clarifying_question": clar_q,
            "workflow_status": "parsed",
        }

    @step("execute-order", "tool")
    async def execute_order_node(self, state: dict[str, Any]) -> dict[str, Any]:
        start = time.perf_counter()
        query = OrderQuery(**(state.get("parsed_query") or {}))
        clarifications = state.get("clarifications") or {}
        org_id = state["organization_id"]

        order_data: dict[str, Any] | None = None
        orders_list: list[dict[str, Any]] = []
        action_taken = "not_found"

        if query.intent == "list" or (not query.order_number and query.customer_email):
            orders_list = await list_customer_orders(self.db, org_id, query.customer_email)
            action_taken = "listed"
            if query.intent == "track" and len(orders_list) == 1:
                order_data = orders_list[0]
                action_taken = "tracked"

        elif query.order_number:
            if query.intent == "cancel":
                if clarifications.get("confirmed") is False:
                    found = await find_order(self.db, org_id, query.order_number)
                    order_data = serialize_order(found) if found else None
                    action_taken = "aborted" if found else "not_found"
                else:
                    reason = query.cancel_reason or "Customer requested cancellation via AI assistant"
                    order_data, action_taken, _ = await cancel_order_record(
                        self.db, org_id, query.order_number, reason=reason
                    )
            else:
                found = await find_order(self.db, org_id, query.order_number)
                if found:
                    order_data = serialize_order(found)
                    action_taken = "tracked"

        observability.log_workflow_step(
            step="order_execute_action",
            thread_id=state.get("thread_id"),
            duration_ms=(time.perf_counter() - start) * 1000,
            metadata={"action_taken": action_taken, "order_number": query.order_number},
        )
        return {
            "action_taken": action_taken,
            "order": order_data,
            "orders": orders_list,
            "workflow_status": "executed",
        }

    @step("compose-answer", "span")
    async def compose_answer_node(self, state: dict[str, Any]) -> dict[str, Any]:
        start = time.perf_counter()
        prompt = COMPOSE_ORDER_PROMPT.format(
            user_query=_extract_query(state),
            action_taken=state.get("action_taken", "tracked"),
            order_json=json.dumps(state.get("order"), indent=2),
            orders_json=json.dumps((state.get("orders") or [])[:5], indent=2),
        )
        answer = await self.llm.generate_structured(prompt, OrderAgentAnswer)

        observability.log_workflow_step(
            step="order_compose_answer",
            thread_id=state.get("thread_id"),
            duration_ms=(time.perf_counter() - start) * 1000,
            metadata={"action_taken": state.get("action_taken")},
        )
        return {
            "messages": [AIMessage(content=answer.summary_reply)],
            "final_reply": answer.summary_reply,
            "follow_up_suggestions": answer.follow_up_suggestions,
            "workflow_status": "resolved",
        }
