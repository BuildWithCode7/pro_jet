import pytest
import uuid
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from sqlalchemy import select
from app.models.user import Organization, User
from app.models.document import Document
from app.models.source import Source, SourceChunk
from app.agents.nodes import AgentNodes
from app.agents.graph import build_graph

@pytest.mark.asyncio
async def test_workflow_execution_interrupt_and_approval(
    test_db, mock_llm, version_service, audit_service
):
    # Setup organization, user, document, and knowledge chunk
    res = await test_db.execute(select(Organization))
    org = res.scalars().first()

    u_res = await test_db.execute(select(User).where(User.organization_id == org.id))
    user = u_res.scalars().first()

    src = Source(
        id=uuid.uuid4(),
        organization_id=org.id,
        title="Approved Capabilities",
        source_type="pdf",
        content_hash="h1",
        approval_status="approved",
        access_level="organization"
    )
    test_db.add(src)
    await test_db.flush()

    chunk_id = uuid.uuid4()
    chunk = SourceChunk(
        id=chunk_id,
        organization_id=org.id,
        source_id=src.id,
        chunk_index=0,
        content="Nexora delivers 99.9% monthly availability with SOC 2 compliance.",
        page_number=1
    )
    test_db.add(chunk)

    doc = Document(
        id=uuid.uuid4(),
        organization_id=org.id,
        owner_id=user.id,
        title="Acme Proposal",
        document_type="proposal",
        status="uploaded"
    )
    test_db.add(doc)
    await test_db.commit()

    checkpointer = MemorySaver()
    nodes = AgentNodes(db=test_db, llm=mock_llm)
    graph = build_graph(
        nodes=nodes,
        version_service=version_service,
        audit_service=audit_service,
        checkpointer=checkpointer
    )

    thread_id = f"test_thread_{doc.id}"
    config = {"configurable": {"thread_id": thread_id}}

    initial_state = {
        "organization_id": str(org.id),
        "user_id": str(user.id),
        "document_id": str(doc.id),
        "thread_id": thread_id,
        "title": doc.title,
        "request": "RFP response for Acme Corp",
        "document_type": "proposal",
        "input_mode": "rfp",
        "source_text": "Acme Corp RFP text.",
        "user_inputs": {},
        "review_attempts": 0,
        "workflow_status": "running"
    }

    # Step 1: Execute graph until first interrupt (Missing Information)
    step1 = await graph.ainvoke(initial_state, config=config)
    assert "__interrupt__" in step1
    interrupt1 = step1["__interrupt__"][0].value
    assert interrupt1["type"] == "missing_information"

    # Step 2: Resume providing missing information
    resume_answers = {
        "Client target budget": "$250,000",
        "Target project start date": "Q1 2027"
    }
    step2 = await graph.ainvoke(Command(resume=resume_answers), config=config)
    assert "__interrupt__" in step2
    interrupt2 = step2["__interrupt__"][0].value
    assert interrupt2["type"] == "human_approval"
    assert "version_hash" in interrupt2
    assert interrupt2["document_id"] == str(doc.id)

    # Step 3: Approve exact version hash
    approval_decision = {
        "approved": True,
        "version_hash": interrupt2["version_hash"],
        "approver_id": str(user.id),
        "comments": "Audited and approved for client delivery."
    }
    step3 = await graph.ainvoke(Command(resume=approval_decision), config=config)
    
    assert step3.get("workflow_status") == "completed"
    assert "exported_file" in step3
    assert step3["exported_file"].endswith(".docx")
