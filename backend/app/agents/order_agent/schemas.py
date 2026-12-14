from typing import Any
from pydantic import BaseModel, Field


class OrderQuery(BaseModel):
    intent: str = "track"  # track, cancel, list
    order_number: str | None = None
    customer_email: str | None = None
    cancel_reason: str | None = None
    confirmed: bool = False
    needs_clarification: bool = False
    clarifying_question: str | None = None


class OrderAgentAnswer(BaseModel):
    summary_reply: str
    follow_up_suggestions: list[str] = Field(default_factory=list)


class OrderAgentRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    thread_id: str | None = None
    confirm: bool | None = None
    clarifications: dict[str, Any] = Field(default_factory=dict)


class OrderAgentResponse(BaseModel):
    thread_id: str
    status: str  # resolved, awaiting_clarification, awaiting_confirmation
    action_taken: str  # tracked, listed, cancelled, blocked, not_found, clarification_needed, confirmation_required
    reply: str
    parsed_query: dict[str, Any] = Field(default_factory=dict)
    order: dict[str, Any] | None = None
    orders: list[dict[str, Any]] = Field(default_factory=list)
    clarifying_question: str | None = None
    follow_up_suggestions: list[str] = Field(default_factory=list)
