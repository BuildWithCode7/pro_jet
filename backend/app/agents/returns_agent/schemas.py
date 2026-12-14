from typing import Any
from pydantic import BaseModel, Field


class ReturnQuery(BaseModel):
    intent: str = "policy_question"  # check_eligibility, create_return, policy_question
    order_number: str | None = None
    customer_email: str | None = None
    reason: str | None = None
    resolution_type: str = "refund"  # refund, replacement
    confirmed: bool = False
    needs_clarification: bool = False
    clarifying_question: str | None = None


class ReturnAgentAnswer(BaseModel):
    summary_reply: str
    follow_up_suggestions: list[str] = Field(default_factory=list)


class ReturnAgentRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    thread_id: str | None = None
    confirm: bool | None = None
    clarifications: dict[str, Any] = Field(default_factory=dict)


class ReturnAgentResponse(BaseModel):
    thread_id: str
    status: str  # resolved, awaiting_clarification, awaiting_confirmation
    eligibility_status: str  # eligible, ineligible, return_created, already_requested, policy_answered, not_found, aborted, clarification_needed, confirmation_required
    reply: str
    parsed_query: dict[str, Any] = Field(default_factory=dict)
    order: dict[str, Any] | None = None
    return_record: dict[str, Any] | None = None
    policy_summary: dict[str, Any] = Field(default_factory=dict)
    clarifying_question: str | None = None
    follow_up_suggestions: list[str] = Field(default_factory=list)
