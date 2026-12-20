import json
import time
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.tracing import step
from app.agents.order_agent.order_service import find_order, serialize_order
from app.agents.returns_agent.return_service import (
    evaluate_return_eligibility,
    get_return_policy_info,
    submit_return_request,
)
from app.agents.returns_agent.schemas import ReturnAgentAnswer, ReturnQuery
from app.llm.base import LLMService
from app.services.observability import observability


PARSE_RETURN_PROMPT = """Extract return, replacement, or refund policy intent from the customer's query.

Rules:
- Set `intent` to:
  - "check_eligibility": asking whether an order qualifies for return/refund
  - "create_return": requesting to submit/start/file a return or replacement for an order
  - "policy_question": general return policy / refund timeline question (no order number required)
- Extract `order_number` if mentioned (e.g., ORD-2026-1002).
- Extract `reason` for returning if mentioned (e.g., wrong size, damaged, defective).
- Set `resolution_type` to "replacement" if customer asks for exchange/replacement, else "refund".
- Set `confirmed=true` ONLY if customer explicitly confirmed submitting the return.
- Set `needs_clarification=true` ONLY if intent is "check_eligibility" or "create_return" AND `order_number` is missing.

CLARIFICATIONS: {clarifications_json}
USER_QUERY:
{user_query}
"""

COMPOSE_RETURN_PROMPT = """You are the ShopSphere Returns & Refund Policy Agent.
Respond clearly using ONLY the verified order, eligibility, return record, and policy details below. Never invent refund timelines or order statuses.

USER_QUERY: {user_query}
ELIGIBILITY_STATUS: {eligibility_status}
ORDER_DATA:
{order_json}
RETURN_RECORD:
{return_json}
POLICY_AND_DETAILS:
{policy_json}
"""


def _extract_query(state: dict[str, Any]) -> str:
    if state.get("user_query"):
        return str(state["user_query"])
    for msg in reversed(state.get("messages") or []):
        if isinstance(msg, HumanMessage):
            return str(msg.content)
    return ""


class ReturnsNodes:
    """Three-step workflow nodes for Agent #3: Parse -> Check Policy/Submit Return -> Compose Reply."""

    def __init__(self, db: AsyncSession, llm: LLMService, embedder=None):
        self.db = db
        self.llm = llm
        self.embedder = embedder

    @step("parse-query", "span")
    async def parse_query_node(self, state: dict[str, Any]) -> dict[str, Any]:
        start = time.perf_counter()
        clarifications = state.get("clarifications") or {}
        user_query = _extract_query(state)

        prompt = PARSE_RETURN_PROMPT.format(
            clarifications_json=json.dumps(clarifications),
            user_query=user_query,
        )
        parsed = await self.llm.generate_structured(prompt, ReturnQuery)
        if clarifications.get("confirmed") is True:
            parsed.confirmed = True

        clar_q = None if clarifications else (parsed.clarifying_question if parsed.needs_clarification else None)
        observability.log_workflow_step(
            step="returns_parse_query",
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

    @step("execute-return", "tool")
    async def execute_return_node(self, state: dict[str, Any]) -> dict[str, Any]:
        start = time.perf_counter()
        query = ReturnQuery(**(state.get("parsed_query") or {}))
        clarifications = state.get("clarifications") or {}
        org_id = state["organization_id"]

        policy_summary = await get_return_policy_info(self.db, org_id, embedder=self.embedder)
        order_data: dict[str, Any] | None = None
        return_record: dict[str, Any] | None = None
        eligibility_status = "policy_answered"

        if query.intent == "policy_question" and not query.order_number:
            eligibility_status = "policy_answered"
        elif query.order_number:
            found = await find_order(self.db, org_id, query.order_number)
            if not found:
                eligibility_status = "not_found"
            elif query.intent == "create_return":
                if clarifications.get("confirmed") is False:
                    order_data = serialize_order(found)
                    eligibility_status = "aborted"
                else:
                    reason = query.reason or "Customer requested return via AI assistant"
                    order_data, return_record, eligibility_status, msg = await submit_return_request(
                        self.db, org_id, query.order_number, reason=reason, resolution_type=query.resolution_type
                    )
                    policy_summary = {**policy_summary, "reason": msg}
            else:
                order_data = serialize_order(found)
                elig = evaluate_return_eligibility(found)
                eligibility_status = elig["eligibility_status"]
                return_record = elig.get("existing_return")
                policy_summary = {**policy_summary, **elig}

        observability.log_workflow_step(
            step="returns_execute_policy",
            thread_id=state.get("thread_id"),
            duration_ms=(time.perf_counter() - start) * 1000,
            metadata={"eligibility_status": eligibility_status, "order_number": query.order_number},
        )
        return {
            "eligibility_status": eligibility_status,
            "order": order_data,
            "return_record": return_record,
            "policy_summary": policy_summary,
            "workflow_status": "executed",
        }

    @step("compose-answer", "span")
    async def compose_answer_node(self, state: dict[str, Any]) -> dict[str, Any]:
        start = time.perf_counter()
        prompt = COMPOSE_RETURN_PROMPT.format(
            user_query=_extract_query(state),
            eligibility_status=state.get("eligibility_status", "policy_answered"),
            order_json=json.dumps(state.get("order"), indent=2),
            return_json=json.dumps(state.get("return_record"), indent=2),
            policy_json=json.dumps(state.get("policy_summary", {}), indent=2),
        )
        answer = await self.llm.generate_structured(prompt, ReturnAgentAnswer)

        observability.log_workflow_step(
            step="returns_compose_answer",
            thread_id=state.get("thread_id"),
            duration_ms=(time.perf_counter() - start) * 1000,
            metadata={"eligibility_status": state.get("eligibility_status")},
        )
        return {
            "messages": [AIMessage(content=answer.summary_reply)],
            "final_reply": answer.summary_reply,
            "follow_up_suggestions": answer.follow_up_suggestions,
            "workflow_status": "resolved",
        }
