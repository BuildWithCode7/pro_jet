from pydantic import BaseModel, Field

from app.agents.search_agent.search_schemas import ProductSearchQuery


class Claim(BaseModel):
    claim_id: str
    text: str
    evidence_chunk_ids: list[str] = Field(default_factory=list)
    provenance: str = "company_knowledge"  # company_knowledge, order_data, user_input


class TicketTriage(BaseModel):
    category: str = "general"  # product_search, order_tracking, returns_refund, billing, technical, account, security, general
    priority: str = "medium"   # low, medium, high, urgent
    sentiment: str = "neutral" # positive, neutral, frustrated
    summary: str = ""
    is_product_search: bool = False
    product_filters: ProductSearchQuery | None = None
    refines_previous_search: bool = False
    is_order_request: bool = False
    is_return_request: bool = False
    needs_clarification: bool = False
    clarifying_questions: list[str] = Field(default_factory=list)
    escalation_required: bool = False
    escalation_reason: str | None = None


class SupportDraft(BaseModel):
    reply_text: str
    claims: list[Claim] = Field(default_factory=list)
    confidence_score: int = Field(ge=0, le=100, default=85)
    suggested_actions: list[str] = Field(default_factory=list)
    needs_human_agent: bool = False
    escalation_reason: str | None = None


class SupportReviewResult(BaseModel):
    passed: bool = True
    policy_compliant: bool = True
    completeness_score: int = Field(ge=0, le=100, default=95)
    issues: list[str] = Field(default_factory=list)
    unsupported_claim_ids: list[str] = Field(default_factory=list)
    requires_human_approval: bool = False
