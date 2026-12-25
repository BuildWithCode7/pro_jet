from typing import Any
from langgraph.graph import MessagesState


class SupervisorState(MessagesState, total=False):
    """State for the Multi-Agent Supervisor team (Agentic-LanggraphCrash-course style)."""

    organization_id: str
    user_id: str
    thread_id: str

    next_agent: str
    current_task: str
    active_agent: str
    last_search: dict[str, Any]
    matched_products: list[dict[str, Any]]
    order_data: dict[str, Any] | None
    orders_list: list[dict[str, Any]]
    return_record: dict[str, Any] | None
    policy_summary: dict[str, Any]
    papers: list[dict[str, Any]]
    citations: list[dict[str, Any]]
    final_reply: str
    task_complete: bool
