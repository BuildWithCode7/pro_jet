import pytest
import uuid
from sqlalchemy import select
from app.models.user import Organization
from app.models.source import Source, SourceChunk
from app.services.citations import validate_citations

@pytest.mark.asyncio
async def test_deterministic_citation_validation(test_db):
    res = await test_db.execute(select(Organization))
    org = res.scalars().first()

    # Create approved source & chunk
    src = Source(
        id=uuid.uuid4(),
        organization_id=org.id,
        title="Security Compliance Whitepaper",
        source_type="pdf",
        content_hash="sechash123",
        approval_status="approved",
        access_level="organization"
    )
    test_db.add(src)
    await test_db.flush()

    chunk = SourceChunk(
        id=uuid.uuid4(),
        organization_id=org.id,
        source_id=src.id,
        chunk_index=0,
        content="All data encrypted at rest using AES-256 and in transit via TLS 1.3.",
        page_number=5
    )
    test_db.add(chunk)
    await test_db.commit()

    claims = [
        {
            "claim_id": "claim_001",
            "text": "All data encrypted at rest using AES-256.",
            "evidence_chunk_ids": [str(chunk.id)]
        },
        {
            "claim_id": "claim_002",
            "text": "Our platform has zero historical downtime.",
            "evidence_chunk_ids": [str(uuid.uuid4())]  # Fabricated chunk ID
        },
        {
            "claim_id": "claim_003",
            "text": "Unsupported claim with no citation.",
            "evidence_chunk_ids": []
        },
        {
            "claim_id": "claim_004",
            "text": "Client requires kickoff on Jan 15th.",
            "evidence_chunk_ids": [],
            "provenance": "user_input"
        }
    ]

    results = await validate_citations(test_db, org.id, claims)

    res_map = {r["claim_id"]: r for r in results}

    # Claim 001: Verified against real database chunk
    assert res_map["claim_001"]["supported"] is True
    assert res_map["claim_001"]["status"] == "verified"

    # Claim 002: Fabricated chunk ID rejected
    assert res_map["claim_002"]["supported"] is False
    assert res_map["claim_002"]["status"] == "unsupported"

    # Claim 003: No evidence rejected
    assert res_map["claim_003"]["supported"] is False
    assert res_map["claim_003"]["status"] == "unsupported"

    # Claim 004: Direct user input accepted with user_provided status
    assert res_map["claim_004"]["supported"] is True
    assert res_map["claim_004"]["status"] == "user_provided"
