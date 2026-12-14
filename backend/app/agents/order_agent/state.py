from typing import Any
from langgraph.graph import MessagesState


class OrderState(MessagesState, total=False):
    """State for Agent #2 (Order Tracking & Cancellation Agent)."""

    organization_id: str
    user_id: str
    thread_id: str
    user_query: str
    clarifications: dict[str, Any]

    parsed_query: dict[str, Any]
    clarifying_question: str | None
    confirmation_required: bool

    action_taken: str
    order: dict[str, Any] | None
    orders: list[dict[str, Any]]
    final_reply: str
    follow_up_suggestions: list[str]
    workflow_status: str
