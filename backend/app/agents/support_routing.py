from typing import Any


def route_after_triage(state: dict[str, Any]) -> str:
    """Pause for clarification or delegate to Search, Order, Returns, or Support KB workflow."""
    if state.get("clarifying_questions"):
        return "ask_clarification"
    if state.get("is_return_request"):
        return "returns_lookup"
    if state.get("is_order_request"):
        return "order_lookup"
    if state.get("is_product_search"):
        return "search_catalog"
    return "retrieve_kb"


def route_after_support_review(state: dict[str, Any]) -> str:
    """
    Retry draft if review failed and retries remain;
    otherwise persist draft and either auto-send or route to human agent gate.
    """
    report = state.get("review_report", {})
    if not report.get("passed", False):
        if state.get("review_attempts", 0) < 2 and state.get("retrieved_chunks"):
            return "draft_reply"
    return "save_draft"


def route_after_save_draft(state: dict[str, Any]) -> str:
    """Auto-send verified low-risk KB answers; route escalated/sensitive drafts to human agent."""
    if state.get("auto_send_allowed") is True:
        return "send_reply"
    return "human_agent_gate"


def route_after_agent_gate(state: dict[str, Any]) -> str:
    """Send approved agent reply or keep ticket escalated."""
    decision = state.get("agent_decision", {})
    if decision.get("approved") is True:
        return "send_reply"
    return "escalated_unresolved"
