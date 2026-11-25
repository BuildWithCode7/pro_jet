import uuid
from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict

class ChunkOut(BaseModel):
    id: uuid.UUID
    chunk_index: int
    content: str
    page_number: int | None
    metadata_json: dict[str, Any]
    model_config = ConfigDict(from_attributes=True)

class SourceOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    title: str
    source_type: str
    content_hash: str
    approval_status: str
    access_level: str
    created_at: datetime
    metadata_json: dict[str, Any]
    chunks: list[ChunkOut] = []
    model_config = ConfigDict(from_attributes=True)
