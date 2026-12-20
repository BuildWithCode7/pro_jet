import uuid
from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    message: str
    ticket_id: uuid.UUID | None = None
    subject: str | None = None
    customer_email: str = "customer@example.com"
    customer_name: str | None = None


class ChatResponse(BaseModel):
    papers: list[dict[str, Any]] = Field(default_factory=list)
    ticket_id: uuid.UUID | None
    thread_id: str | None = None
    status: str
    reply: str
    clarifying_questions: list[str] = Field(default_factory=list)
    citations: list[dict[str, Any]] = Field(default_factory=list)
    matched_products: list[dict[str, Any]] = Field(default_factory=list)
    search_parsed_query: dict[str, Any] = Field(default_factory=dict)
    order_info: dict[str, Any] | None = None
    return_info: dict[str, Any] | None = None
    requires_escalation: bool = False
    escalation_reason: str | None = None
    category: str = "general"
    priority: str = "medium"
    sentiment: str = "neutral"


class TicketCreateRequest(BaseModel):
    subject: str
    message: str
    customer_email: str = "customer@example.com"
    customer_name: str | None = None
    channel: str = "ticket_form"


class TicketReplyRequest(BaseModel):
    message: str
    clarifications: dict[str, Any] = Field(default_factory=dict)


class AgentDecisionRequest(BaseModel):
    approved: bool
    reply_hash: str
    edited_reply: str | None = None
    comments: str | None = None


class TicketMessageOut(BaseModel):
    id: uuid.UUID
    sender_type: str
    content: str
    content_hash: str
    citations: list[dict[str, Any]] = Field(default_factory=list)
    review_report: dict[str, Any] = Field(default_factory=dict)
    is_approved: bool
    approved_at: datetime | None = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class TicketOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    customer_email: str
    customer_name: str | None
    subject: str
    channel: str
    status: str
    category: str
    priority: str
    sentiment: str
    requires_escalation: bool
    escalation_reason: str | None
    thread_id: str | None
    current_reply_hash: str | None
    triage_metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class TicketDetailOut(TicketOut):
    messages: list[TicketMessageOut] = Field(default_factory=list)


class SupportAnalyticsOut(BaseModel):
    total_tickets: int
    auto_resolved: int
    escalated_or_pending: int
    awaiting_clarification: int
    by_category: dict[str, int] = Field(default_factory=dict)
    by_priority: dict[str, int] = Field(default_factory=dict)
