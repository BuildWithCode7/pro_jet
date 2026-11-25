import uuid
from datetime import datetime
from pydantic import BaseModel, ConfigDict

class TemplateOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    description: str | None
    version: int
    is_approved: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
