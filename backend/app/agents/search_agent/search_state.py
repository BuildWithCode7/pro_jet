from typing import Any, TypedDict


class SearchState(TypedDict, total=False):
    organization_id: str
    user_id: str
    thread_id: str
    user_query: str
    clarifications: dict[str, Any]

    parsed_query: dict[str, Any]
    clarifying_question: str | None

    total_catalog_checked: int
    matches: list[dict[str, Any]]
    exact_count: int
    partial_count: int
    out_of_stock_count: int

    availability_verdict: str
    final_reply: str
    follow_up_suggestions: list[str]
    workflow_status: str
