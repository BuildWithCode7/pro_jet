import uuid
from types import SimpleNamespace

import pytest
from langfuse import Langfuse
from langchain_core.messages import HumanMessage
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from sqlalchemy import select

from app.agents.supervisor import build_supervisor_graph
from app.llm.base import LLMService, LLMResult
from app.llm.chat_model import create_chat_model
from app.models.user import User
from app.services import tracing
from app.services.ecommerce_seed import ensure_store_seeded


@pytest.fixture
def spans(monkeypatch):
    exporter = InMemorySpanExporter()
    client = Langfuse(public_key="pk-lf-" + str(uuid.uuid4()), secret_key="test",
                      base_url="http://localhost:3001", span_exporter=exporter)
    monkeypatch.setattr(tracing, "_client", client)
    monkeypatch.setattr(tracing, "_key", b"test")

    def read():
        client.flush()
        return exporter.get_finished_spans()

    yield read
    client.shutdown()


async def test_supervisor_trace(spans, test_db):
    user = await test_db.scalar(select(User))
    await ensure_store_seeded(test_db, user.organization_id)
    graph = build_supervisor_graph(chat_model=create_chat_model(provider="mock"),
                                   db=test_db, llm=LLMService(provider="mock"))
    message = "Looking for black wireless ANC headphones under $200"
    result = await tracing.run_graph("shopsphere-supervisor", user, "private-thread", graph, {
        "organization_id": str(user.organization_id), "current_task": message,
        "messages": [HumanMessage(content=message)],
    }, config={"configurable": {"thread_id": "private-thread"}})
    assert result["active_agent"] == "search_agent"
    records = spans()
    by_name = {span.name: span for span in records}
    assert len({s.context.trace_id for s in records}) == 1
    root = by_name["shopsphere-supervisor"]
    assert by_name["search-agent"].parent.span_id == root.context.span_id
    assert by_name["execute-search"].parent.span_id == by_name["search-agent"].context.span_id
    assert by_name["structured:ProductSearchQuery"].parent.span_id == by_name["parse-query"].context.span_id
    assert "exact_count" in by_name["execute-search"].attributes["langfuse.observation.output"]
    assert root.attributes["session.id"] and root.attributes["user.id"]
    payload = str([dict(s.attributes) for s in records])
    for private in [message, user.email, str(user.id), str(user.organization_id), "private-thread"]:
        assert private not in payload


async def test_tokens_and_redacted_failure(spans):
    class Provider:
        model = "test-model"
        provider_name = "test"

        async def generate_text(self, prompt):
            if prompt == "fail":
                raise RuntimeError("secret error details")
            return LLMResult(value="secret output", input_tokens=5, output_tokens=2)

    await tracing.generate(Provider(), "test-generation", "secret input")
    with pytest.raises(RuntimeError, match="secret error"):
        await tracing.generate(Provider(), "failed-generation", "fail")
    good, failed = spans()
    assert "5" in good.attributes["langfuse.observation.usage_details"]
    assert failed.attributes["langfuse.observation.level"] == "ERROR"
    assert not failed.events
    assert "secret" not in str([dict(s.attributes) for s in [good, failed]])


async def test_tracing_failure_does_not_retry_operation(monkeypatch):
    monkeypatch.setattr(tracing, "_client", SimpleNamespace())
    calls = []

    @tracing.step("test-step")
    async def operation():
        calls.append(1)
        return "ok"

    assert await operation() == "ok"
    assert calls == [1]
