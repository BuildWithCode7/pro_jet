import uuid
from typing import Any
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.audit import AuditLog

class AuditService:
    async def record(
        self,
        db: AsyncSession,
        organization_id: str | uuid.UUID,
        action: str,
        document_id: str | uuid.UUID | None = None,
        actor_id: str | uuid.UUID | None = None,
        entity_type: str | None = None,
        entity_id: str | uuid.UUID | None = None,
        details: dict[str, Any] | None = None,
    ) -> AuditLog:
        """Create an append-only audit log entry."""
        org_uuid = uuid.UUID(str(organization_id))
        doc_uuid = uuid.UUID(str(document_id)) if document_id else None
        act_uuid = uuid.UUID(str(actor_id)) if actor_id else None
        ent_uuid = uuid.UUID(str(entity_id)) if entity_id else None

        log_entry = AuditLog(
            organization_id=org_uuid,
            document_id=doc_uuid,
            actor_id=act_uuid,
            action=action,
            entity_type=entity_type or "document",
            entity_id=ent_uuid or doc_uuid,
            details=details or {}
        )
        db.add(log_entry)
        await db.commit()
        await db.refresh(log_entry)
        return log_entry
