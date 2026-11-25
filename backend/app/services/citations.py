import uuid
from typing import Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.source import Source, SourceChunk

async def validate_citations(
    db: AsyncSession,
    organization_id: str | uuid.UUID,
    claims: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Validates claim-to-chunk provenance deterministically.
    Checks existence, tenant isolation, and approval status of evidence chunks.
    """
    org_uuid = uuid.UUID(str(organization_id))
    results = []

    for claim in claims:
        claim_id = claim.get("claim_id", "unknown_claim")
        chunk_ids = claim.get("evidence_chunk_ids", [])

        if not chunk_ids:
            # Check if this was user provided
            if claim.get("provenance") == "user_input":
                results.append({
                    "claim_id": claim_id,
                    "text": claim.get("text", ""),
                    "supported": True,
                    "status": "user_provided",
                    "evidence": [],
                    "reason": "Direct user input"
                })
            else:
                results.append({
                    "claim_id": claim_id,
                    "text": claim.get("text", ""),
                    "supported": False,
                    "status": "unsupported",
                    "evidence": [],
                    "reason": "No evidence supplied"
                })
            continue

        # Convert chunk IDs to UUIDs safely
        valid_uuids = []
        for cid in chunk_ids:
            try:
                valid_uuids.append(uuid.UUID(str(cid)))
            except (ValueError, TypeError):
                pass

        if not valid_uuids:
            results.append({
                "claim_id": claim_id,
                "text": claim.get("text", ""),
                "supported": False,
                "status": "unsupported",
                "evidence": [],
                "reason": "Invalid chunk UUID format"
            })
            continue

        query = (
            select(SourceChunk.id, SourceChunk.content, Source.title.label("source_title"), Source.approval_status)
            .join(Source, Source.id == SourceChunk.source_id)
            .where(
                SourceChunk.id.in_(valid_uuids),
                SourceChunk.organization_id == org_uuid,
                Source.organization_id == org_uuid,
                Source.approval_status == "approved"
            )
        )
        res = await db.execute(query)
        chunks = res.mappings().all()

        found_ids = {row["id"] for row in chunks}
        is_supported = (len(found_ids) == len(set(valid_uuids))) and len(found_ids) > 0

        status = "verified" if is_supported else "unsupported"
        reason = None if is_supported else "Missing, unauthorized, or unapproved evidence chunk"

        results.append({
            "claim_id": claim_id,
            "text": claim.get("text", ""),
            "supported": is_supported,
            "status": status,
            "evidence": [dict(r) for r in chunks],
            "reason": reason
        })

    return results
