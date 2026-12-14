import pytest
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from sqlalchemy import select

from app.agents.search_agent import human_assistance, make_search_catalog_tool, make_search_tool_graph
from app.agents.supervisor import build_supervisor_graph
from app.llm.base import LLMService
from app.llm.chat_model import create_chat_model
from app.models.user import Organization
from app.services.ecommerce_seed import ensure_store_seeded


@pytest.mark.asyncio
async def test_search_tool_graph_react_and_human_assistance(test_db):
    """Verify 1-BasicChatbot / 2-HumanAssistance / 3-Debugging ToolNode + interrupt patterns."""
    org = (await test_db.execute(select(Organization).limit(1))).scalar_one()
    await ensure_store_seeded(test_db, org.id)

    chat_model = create_chat_model(provider="mock")
    search_tool = make_search_catalog_tool(test_db, org.id)
    graph = make_search_tool_graph(
        chat_model=chat_model,
        tools=[search_tool, human_assistance],
        checkpointer=MemorySaver(),
    )

    # 1. ReAct tool calling loop -> search_catalog_tool runs -> final AIMessage
    res = await graph.ainvoke(
        {"messages": [HumanMessage(content="Do you have a burgundy cotton hoodie in size L under $70?")]},
        config={"configurable": {"thread_id": "tool_search_1"}},
    )
    final_text = str(res["messages"][-1].content)
    assert "FA-HD-320" in final_text
    assert "available" in final_text.lower()

    # 2. Human-in-the-loop @tool interrupt() -> Command(resume=...)
    paused = await graph.ainvoke(
        {"messages": [HumanMessage(content="I need assistance finding something")]},
        config={"configurable": {"thread_id": "tool_hitl_1"}},
    )
    assert paused.get("__interrupt__")

    resumed = await graph.ainvoke(
        Command(resume={"data": "Looking for whey protein chocolate 2kg"}),
        config={"configurable": {"thread_id": "tool_hitl_1"}},
    )
    assert not resumed.get("__interrupt__")
    assert "whey protein" in str(resumed["messages"][-1].content).lower()


@pytest.mark.asyncio
async def test_supervisor_multi_agent_routing(test_db):
    """Verify Agents/multiaiagent.ipynb SupervisorState + router flow across search & support."""
    org = (await test_db.execute(select(Organization).limit(1))).scalar_one()
    await ensure_store_seeded(test_db, org.id)

    graph = build_supervisor_graph(
        chat_model=create_chat_model(provider="mock"),
        db=test_db,
        llm=LLMService(provider="mock"),
    )

    # 1. Product query routed Supervisor -> search_agent -> Supervisor -> END
    search_out = await graph.ainvoke(
        {
            "organization_id": str(org.id),
            "messages": [HumanMessage(content="Looking for black wireless ANC headphones under $200")],
        },
        config={"configurable": {"thread_id": "sup_search_1"}},
    )
    assert search_out["next_agent"] == "end"
    assert search_out["task_complete"] is True
    assert search_out["matched_products"][0]["sku"] == "EL-HD-901"

    # 2. Support policy question routed Supervisor -> support_agent -> Supervisor -> END
    support_out = await graph.ainvoke(
        {
            "organization_id": str(org.id),
            "messages": [HumanMessage(content="What is your SLA uptime policy?")],
        },
        config={"configurable": {"thread_id": "sup_support_1"}},
    )
    assert support_out["next_agent"] == "end"
    assert support_out["task_complete"] is True
    assert support_out["final_reply"]


def test_studio_graph_export_compiles(monkeypatch):
    """Verify langgraph.json target imports and compiles cleanly without paid keys."""
    monkeypatch.setenv("STUDIO_LLM_PROVIDER", "mock")
    from app.agents.studio import make_studio_search_agent

    compiled = make_studio_search_agent()
    assert compiled is not None
