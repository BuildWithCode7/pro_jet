import uuid
from datetime import datetime
from pydantic import BaseModel, ConfigDict

class ApprovalActionRequest(BaseModel):
    approved: bool
    version_hash: str
    comments: str | None = None

class ApprovalOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    document_id: uuid.UUID
    version_id: uuid.UUID
    approver_id: uuid.UUID
    status: str
    comments: str | None
    version_hash: str
    approved_at: datetime | None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
