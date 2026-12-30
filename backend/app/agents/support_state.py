from typing import Any, TypedDict


class SupportState(TypedDict, total=False):
    # Identity
    organization_id: str
    user_id: str
    ticket_id: str
    thread_id: str
    customer_email: str
    subject: str
    channel: str

    # Customer Input
    new_chat: bool
    customer_message: str
    conversation_history: list[dict[str, str]]
    clarifications: dict[str, Any]

    # Triage & Classification
    triage: dict[str, Any]
    category: str
    priority: str
    sentiment: str
    is_product_search: bool
    is_order_request: bool
    is_return_request: bool
    clarifying_questions: list[str]
    escalation_required: bool
    escalation_reason: str | None

    # Retrieval, Catalog Search, Orders & Returns
    retrieved_chunks: list[dict[str, Any]]
    search_parsed_query: dict[str, Any]
    matched_products: list[dict[str, Any]]
    order_info: dict[str, Any] | None
    return_info: dict[str, Any] | None

    # Drafting & Citations
    draft_reply: str
    citations: list[dict[str, Any]]
    confidence_score: int
    suggested_actions: list[str]

    # Review & Integrity
    review_report: dict[str, Any]
    review_attempts: int
    auto_send_allowed: bool
    draft_message_id: str
    reply_hash: str

    # Human Agent Gate
    agent_decision: dict[str, Any]
    approved_reply_hash: str

    # Output
    final_reply: str
    workflow_status: str
