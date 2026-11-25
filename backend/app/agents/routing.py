from typing import Any

def route_after_planning(state: dict[str, Any]) -> str:
    """Route to collect missing information if required, otherwise proceed to retrieval."""
    missing = state.get("missing_information", [])
    if missing:
        return "collect_information"
    return "retrieve"

def route_after_review(state: dict[str, Any]) -> str:
    """Route to version creation if review passed, retry draft if under limit, or manual review."""
    report = state.get("review_report", {})
    if report.get("passed"):
        return "create_version"
    if state.get("review_attempts", 0) >= 2:
        return "manual_review"
    return "draft"

def route_approval(state: dict[str, Any]) -> str:
    """Route to branded export upon positive human approval, or rejection."""
    appr = state.get("approval", {})
    if appr.get("approved") is True:
        return "export"
    return "rejected"
