import httpx
import pytest
from app.tools import arxiv
from app.main import app
from app.database import get_db
from app.llm.chat_model import create_chat_model
from app.llm.base import LLMService
from app.agents.supervisor import build_supervisor_graph
from langchain_core.messages import HumanMessage


FEED = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry>
<id>http://arxiv.org/abs/1706.03762v7</id><title>Attention Is All You Need</title>
<published>2017-06-12T00:00:00Z</published><author><name>A. Author</name></author>
<summary>A sample abstract.</summary></entry></feed>"""


@pytest.fixture
def provider(monkeypatch):
    calls = []

    async def fake(params):
        calls.append(params)
        return arxiv.parse_feed(FEED)

    monkeypatch.setattr(arxiv, "fetch_feed", fake)
    monkeypatch.setattr(arxiv, "_cache", arxiv.OrderedDict())
    monkeypatch.setattr(arxiv, "_next_request", 0)
    return calls


@pytest.mark.parametrize("message", ["Find research papers on graph neural networks",
                                     "/arxiv graph neural networks", "papers about graph neural networks"])
def test_commands(message):
    assert arxiv.parse_command(message) == ("graph neural networks", "relevance")
    assert arxiv.parse_command("Find paper towels under $10") is None
    assert arxiv.parse_command("Track order ORD-2026-1001") is None


async def test_research_endpoint_and_chat(test_db, provider):
    async def override():
        yield test_db

    app.dependency_overrides[get_db] = override
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            res = await client.post("/api/v1/agents/research", json={"query": "1706.03762"})
            assert res.status_code == 200, res.text
            assert res.json()["papers"][0]["pdf"] == "https://arxiv.org/pdf/1706.03762v7"
            chat = await client.post("/api/v1/support/chat", json={"message": "/arxiv 1706.03762"})
            assert chat.status_code == 200, chat.text
            assert chat.json()["ticket_id"] is None
            assert chat.json()["papers"] == res.json()["papers"]
            assert provider == [{"id_list": "1706.03762", "max_results": 1}]
            arxiv._next_request = float("inf")
            for query in ["/arxiv 1706.03762", "latest papers on vision"]:
                response = await client.post("/api/v1/agents/supervisor",
                                             json={"query": query, "thread_id": "same-thread"})
                assert response.status_code == 200, response.text
                assert response.json()["active_agent"] == "research_agent"
                if "vision" in query:
                    assert not response.json()["papers"]
                    assert "busy" in response.json()["reply"]
                else:
                    assert response.json()["papers"] == res.json()["papers"]
            bad = await client.post("/api/v1/agents/research", json={"query": "a@example.com"})
            assert bad.status_code == 422
    finally:
        app.dependency_overrides.pop(get_db, None)


async def test_research_supervisor(test_db, provider):
    graph = build_supervisor_graph(chat_model=create_chat_model(provider="mock"), db=test_db,
                                   llm=LLMService(provider="mock"))
    result = await graph.ainvoke({"messages": [HumanMessage(content="latest papers on transformers")]},
                                 config={"configurable": {"thread_id": "research"}})
    assert result["active_agent"] == "research_agent"
    assert result["papers"][0]["authors"] == ["A. Author"]
    assert provider[0]["sortBy"] == "submittedDate"
    assert provider[0]["search_query"] == 'all:"transformers"'


async def test_timeout_and_throttle(provider, monkeypatch):
    async def fail(params):
        raise httpx.ReadTimeout("timeout")

    monkeypatch.setattr(arxiv, "fetch_feed", fail)
    with pytest.raises(arxiv.ResearchError, match="unavailable"):
        await arxiv.research_reply("networks")
    with pytest.raises(arxiv.ResearchError, match="busy"):
        await arxiv.research_reply("vision")
