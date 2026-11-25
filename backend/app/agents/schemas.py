from pydantic import BaseModel, Field

class Requirements(BaseModel):
    client_name: str | None = None
    deadline: str | None = None
    mandatory_sections: list[str] = Field(default_factory=list)
    evaluation_criteria: list[str] = Field(default_factory=list)
    required_deliverables: list[str] = Field(default_factory=list)
    compliance_requirements: list[str] = Field(default_factory=list)

class OutlineSection(BaseModel):
    title: str
    purpose: str
    required_evidence: list[str] = Field(default_factory=list)

class ProposalOutline(BaseModel):
    sections: list[OutlineSection] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)

class Claim(BaseModel):
    claim_id: str
    text: str
    evidence_chunk_ids: list[str] = Field(default_factory=list)
    provenance: str | None = "company_knowledge"  # "company_knowledge" or "user_input"

class DraftSection(BaseModel):
    title: str
    content: str
    claims: list[Claim] = Field(default_factory=list)

class ReviewResult(BaseModel):
    completeness_score: int = Field(ge=0, le=100, default=100)
    issues: list[str] = Field(default_factory=list)
    unsupported_claim_ids: list[str] = Field(default_factory=list)
    missing_sections: list[str] = Field(default_factory=list)
    consistency_issues: list[str] = Field(default_factory=list)
    passed: bool = True
