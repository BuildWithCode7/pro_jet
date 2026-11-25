import pytest
import uuid
from sqlalchemy import select
from app.models.user import Organization
from app.models.source import Source, SourceChunk
from app.tools.retrieval import search_knowledge_base

@pytest.mark.asyncio
async def test_knowledge_retrieval_tenant_isolation(test_db):
    # Fetch seed organization
    res = await test_db.execute(select(Organization))
    org = res.scalars().first()

    # Create approved knowledge source for Org 1
    src1 = Source(
        id=uuid.uuid4(),
        organization_id=org.id,
        title="Platform SLA Document",
        source_type="pdf",
        content_hash="hash123",
        approval_status="approved",
        access_level="organization"
    )
    test_db.add(src1)
    await test_db.flush()

    chunk1 = SourceChunk(
        id=uuid.uuid4(),
        organization_id=org.id,
        source_id=src1.id,
        chunk_index=0,
        content="Our platform achieved 99.9% uptime commitment.",
        page_number=12
    )
    test_db.add(chunk1)

    # Create unapproved knowledge source for Org 1 (should NOT be retrieved)
    src_unapproved = Source(
        id=uuid.uuid4(),
        organization_id=org.id,
        title="Draft Strategy",
        source_type="docx",
        content_hash="unapp_hash",
        approval_status="pending",
        access_level="organization"
    )
    test_db.add(src_unapproved)
    await test_db.flush()

    chunk_unapproved = SourceChunk(
        id=uuid.uuid4(),
        organization_id=org.id,
        source_id=src_unapproved.id,
        chunk_index=0,
        content="Confidential unapproved draft strategy.",
        page_number=1
    )
    test_db.add(chunk_unapproved)

    # Create source for a DIFFERENT organization (should NOT be retrieved)
    other_org = Organization(id=uuid.uuid4(), name="Other Foreign Tenant")
    test_db.add(other_org)
    await test_db.flush()

    src_foreign = Source(
        id=uuid.uuid4(),
        organization_id=other_org.id,
        title="Foreign Tenant SLA",
        source_type="pdf",
        content_hash="foreign123",
        approval_status="approved",
        access_level="organization"
    )
    test_db.add(src_foreign)
    await test_db.flush()

    chunk_foreign = SourceChunk(
        id=uuid.uuid4(),
        organization_id=other_org.id,
        source_id=src_foreign.id,
        chunk_index=0,
        content="Foreign tenant internal data.",
        page_number=1
    )
    test_db.add(chunk_foreign)
    await test_db.commit()

    # Query for Org 1
    retrieved = await search_knowledge_base(
        db=test_db,
        organization_id=org.id,
        query_text="uptime commitment",
        limit=10
    )

    retrieved_chunk_ids = [r["chunk_id"] for r in retrieved]
    assert chunk1.id in retrieved_chunk_ids
    assert chunk_unapproved.id not in retrieved_chunk_ids
    assert chunk_foreign.id not in retrieved_chunk_ids
