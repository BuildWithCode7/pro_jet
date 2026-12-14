from typing import Any
from langgraph.graph import MessagesState


class ReturnState(MessagesState, total=False):
    """State for Agent #3 (Returns & Refund Policy Agent)."""

    organization_id: str
    user_id: str
    thread_id: str
    user_query: str
    clarifications: dict[str, Any]

    parsed_query: dict[str, Any]
    clarifying_question: str | None

    eligibility_status: str
    order: dict[str, Any] | None
    return_record: dict[str, Any] | None
    policy_summary: dict[str, Any]
    final_reply: str
    follow_up_suggestions: list[str]
    workflow_status: str
