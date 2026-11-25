import uuid
from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict

class DocumentCreate(BaseModel):
    title: str
    document_type: str = "proposal"
    template_id: str | None = None
    source_text: str | None = None
    input_mode: str = "rfp"  # "rfp" or "scratch"

class CitationOut(BaseModel):
    id: uuid.UUID
    claim_id: str
    quoted_evidence: str
    status: str
    source_chunk_id: uuid.UUID | None = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class VersionOut(BaseModel):
    id: uuid.UUID
    version_number: int
    content: dict[str, Any]
    content_hash: str
    template_version: int | None
    created_at: datetime
    citations: list[CitationOut] = []
    model_config = ConfigDict(from_attributes=True)

class DocumentOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    owner_id: uuid.UUID
    template_id: uuid.UUID | None
    title: str
    document_type: str
    status: str
    current_version_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)

class DocumentDetailOut(DocumentOut):
    current_version: VersionOut | None = None
    versions: list[VersionOut] = []
