import uuid
from typing import Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.template import Template

async def get_template(
    db: AsyncSession,
    organization_id: str | uuid.UUID,
    template_id: str | uuid.UUID,
) -> dict[str, Any] | None:
    """Retrieve approved corporate template for tenant."""
    try:
        org_uuid = uuid.UUID(str(organization_id))
        tmpl_uuid = uuid.UUID(str(template_id))
    except (ValueError, TypeError):
        return None

    query = (
        select(Template.id, Template.name, Template.version, Template.storage_key, Template.is_approved)
        .where(
            Template.id == tmpl_uuid,
            Template.organization_id == org_uuid,
            Template.is_approved.is_(True)
        )
        .limit(1)
    )
    result = await db.execute(query)
    row = result.mappings().first()
    return dict(row) if row else None
