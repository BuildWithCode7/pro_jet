import hashlib
import json
import uuid
from typing import Any
from pathlib import Path
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.document import Document, DocumentVersion
from app.models.citation import Citation
from app.services.storage import StorageService

def calculate_content_hash(content: dict) -> str:
    """Calculate deterministic SHA-256 hash using canonical JSON."""
    canonical = json.dumps(
        content,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

class VersionService:
    def __init__(self, storage_service: StorageService | None = None):
        self.storage = storage_service or StorageService()

    async def create_immutable(
        self,
        db: AsyncSession,
        document_id: str | uuid.UUID,
        organization_id: str | uuid.UUID,
        content: dict[str, Any],
        citations: list[dict[str, Any]],
        template: dict[str, Any] | None = None,
        user_id: str | uuid.UUID | None = None,
    ) -> DocumentVersion:
        """Create an immutable document version with canonical hash and citations."""
        doc_uuid = uuid.UUID(str(document_id))
        org_uuid = uuid.UUID(str(organization_id))
        user_uuid = uuid.UUID(str(user_id)) if user_id else None

        # Determine next version number
        q = select(func.coalesce(func.max(DocumentVersion.version_number), 0)).where(
            DocumentVersion.document_id == doc_uuid
        )
        res = await db.execute(q)
        current_max = res.scalar() or 0
        next_version = current_max + 1

        c_hash = calculate_content_hash(content)
        template_ver = template.get("version") if template else 1

        version = DocumentVersion(
            organization_id=org_uuid,
            document_id=doc_uuid,
            version_number=next_version,
            content=content,
            content_hash=c_hash,
            template_version=template_ver,
            created_by=user_uuid
        )
        db.add(version)
        await db.flush()

        # Persist associated citations
        for claim in citations:
            claim_id = claim.get("claim_id", f"claim_{uuid.uuid4().hex[:6]}")
            chunk_ids = claim.get("evidence_chunk_ids", [])
            quoted = claim.get("text", "")
            status = claim.get("status", "verified")

            if chunk_ids:
                for c_id in chunk_ids:
                    try:
                        chunk_uuid = uuid.UUID(str(c_id))
                    except (ValueError, TypeError):
                        chunk_uuid = None
                    cit = Citation(
                        organization_id=org_uuid,
                        version_id=version.id,
                        claim_id=claim_id,
                        source_chunk_id=chunk_uuid,
                        quoted_evidence=quoted,
                        status=status
                    )
                    db.add(cit)
            else:
                cit = Citation(
                    organization_id=org_uuid,
                    version_id=version.id,
                    claim_id=claim_id,
                    source_chunk_id=None,
                    quoted_evidence=quoted,
                    status="unsupported"
                )
                db.add(cit)

        # Update document current version pointer
        doc_q = select(Document).where(Document.id == doc_uuid)
        doc_res = await db.execute(doc_q)
        doc = doc_res.scalar_one_or_none()
        if doc:
            doc.current_version_id = version.id
            doc.status = "drafted"

        await db.commit()
        await db.refresh(version)
        return version

    async def prepare_export(
        self,
        document_id: str | uuid.UUID,
        version_id: str | uuid.UUID
    ) -> str:
        """Allocate a local target path for DOCX rendering."""
        out_name = f"exports/doc_{document_id}_v{version_id}.docx"
        local_path = self.storage.get_local_path(out_name)
        return str(local_path)
