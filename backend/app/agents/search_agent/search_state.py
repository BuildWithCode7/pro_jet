from typing import Any
from langgraph.graph import MessagesState


class SearchState(MessagesState, total=False):
    """
    Search Agent state extending LangGraph MessagesState (add_messages reducer)
    with structured filter and inventory tracking fields.
    """

    organization_id: str
    user_id: str
    thread_id: str
    user_query: str
    clarifications: dict[str, Any]

    parsed_query: dict[str, Any]
    clarifying_question: str | None

    lowest_price: float | None
    total_catalog_checked: int
    matches: list[dict[str, Any]]
    exact_count: int
    partial_count: int
    out_of_stock_count: int

    availability_verdict: str
    final_reply: str
    follow_up_suggestions: list[str]
    workflow_status: str
