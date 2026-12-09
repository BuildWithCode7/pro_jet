from typing import Any
from pydantic import BaseModel, Field


class SearchAgentRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    thread_id: str | None = None
    clarifications: dict[str, Any] = Field(default_factory=dict)


class SearchAgentResponse(BaseModel):
    thread_id: str
    status: str  # resolved, awaiting_clarification
    reply: str
    availability_verdict: str  # available, partial_match, out_of_stock, not_found, clarification_needed
    parsed_query: dict[str, Any] = Field(default_factory=dict)
    total_catalog_checked: int = 0
    exact_count: int = 0
    partial_count: int = 0
    out_of_stock_count: int = 0
    matches: list[dict[str, Any]] = Field(default_factory=list)
    clarifying_question: str | None = None
    follow_up_suggestions: list[str] = Field(default_factory=list)
