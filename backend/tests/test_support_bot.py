import json
import uuid
from unittest.mock import patch

import httpx
import pytest
from sqlalchemy import select

from app.agents.support_schemas import TicketTriage
from app.config import get_settings
from app.database import get_db
from app.dependencies import get_embedder, get_llm_service, get_storage_service
from app.llm.base import (
    GroqLLMProvider,
    LLMConfigurationError,
    LLMQuotaExceededError,
    LLMService,
)
from app.main import app
from app.services.embeddings import EmbeddingService
from app.services.storage import StorageService


def test_groq_provider_config_and_factory(monkeypatch):
    """Verify GROQ_API_KEY requirement and factory resolution."""
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    get_settings.cache_clear()

    with pytest.raises(LLMConfigurationError, match="GROQ_API_KEY is required"):
        LLMService(provider="groq")

    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_12345")
    get_settings.cache_clear()
    svc = LLMService(provider="groq")
    assert svc.provider_name == "groq"
    assert isinstance(svc.adapter, GroqLLMProvider)
    assert svc.adapter.model == "openai/gpt-oss-20b"

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_groq_provider_structured_output_and_rate_limit():
    """Verify Groq OpenAI-compatible structured JSON parsing and 429 error mapping."""
    triage_payload = {
        "category": "billing",
        "priority": "high",
        "sentiment": "frustrated",
        "summary": "Double charge on invoice",
        "needs_clarification": False,
        "clarifying_questions": [],
        "escalation_required": True,
        "escalation_reason": "Refund requested",
    }

    def ok_handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/chat/completions")
        assert request.headers.get("authorization") == "Bearer gsk_mock_key"
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": json.dumps(triage_payload)}}],
                "usage": {"prompt_tokens": 90, "completion_tokens": 35},
            },
        )

    real_async_client = httpx.AsyncClient
    with patch(
        "app.llm.base.httpx.AsyncClient",
        lambda **kw: real_async_client(transport=httpx.MockTransport(ok_handler), timeout=kw.get("timeout")),
    ):
        provider = GroqLLMProvider(model="openai/gpt-oss-20b", api_key="gsk_mock_key")
        res = await provider.generate_structured("Double charge refund", TicketTriage)
        assert res.value.category == "billing"
        assert res.value.escalation_required is True
        assert res.input_tokens == 90
        assert res.output_tokens == 35

    def rate_limit_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": {"message": "Rate limit reached"}})

    with patch(
        "app.llm.base.httpx.AsyncClient",
        lambda **kw: real_async_client(transport=httpx.MockTransport(rate_limit_handler), timeout=kw.get("timeout")),
    ):
        provider = GroqLLMProvider(model="openai/gpt-oss-20b", api_key="gsk_mock_key")
        with pytest.raises(LLMQuotaExceededError, match="429"):
            await provider.generate_structured("test", TicketTriage)


@pytest.mark.asyncio
async def test_support_bot_end_to_end_kb_qa_escalation_and_agent_approval(
    test_db, monkeypatch, tmp_path
):
    """
    End-to-end Customer Support Bot verification:
    1. Ingest support KB FAQ (embedded locally via Sentence Transformers)
    2. Grounded KB technical chat auto-resolves with verified citations
    3. Billing/refund chat triggers human escalation & hash-bound agent gate
    4. Mismatched reply_hash is rejected (409); valid reply_hash approves & resolves
    5. Vague issue triggers clarification interrupt() and resumes cleanly
    """
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    monkeypatch.setenv("STORAGE_LOCAL_DIR", str(tmp_path))
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    get_settings.cache_clear()

    from app import dependencies as deps_mod
    monkeypatch.setattr(deps_mod, "settings", get_settings())

    local_storage = StorageService()
    local_embedder = EmbeddingService(model_name="all-MiniLM-L6-v2", expected_dim=384)

    async def override_get_db():
        yield test_db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_storage_service] = lambda: local_storage
    app.dependency_overrides[get_embedder] = lambda: local_embedder
    app.dependency_overrides[get_llm_service] = lambda: LLMService(provider="mock")

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Upload Support KB article
            kb_res = await client.post(
                "/api/v1/knowledge/sources",
                data={"title": "Platform SLA & Security FAQ", "access_level": "organization"},
                files={
                    "file": (
                        "faq.txt",
                        b"ShopSphere guarantees 99.9% monthly uptime SLA, AES-256 encryption, and SOC 2 Type II compliance.",
                        "text/plain",
                    )
                },
            )
            assert kb_res.status_code == 200, kb_res.text

            # 2. Customer asks a KB-answerable technical question -> auto-resolved with verified citations
            chat_ok = await client.post(
                "/api/v1/support/chat",
                json={
                    "message": "What is your monthly uptime SLA and SOC 2 compliance status?",
                    "customer_email": "tech@client.com",
                },
            )
            assert chat_ok.status_code == 200, chat_ok.text
            ok_data = chat_ok.json()
            assert ok_data["status"] == "resolved"
            assert ok_data["requires_escalation"] is False
            assert len(ok_data["citations"]) >= 1
            assert ok_data["citations"][0]["status"] == "verified"

            # 3. Customer asks for a billing refund -> escalated to human agent gate
            chat_esc = await client.post(
                "/api/v1/support/chat",
                json={
                    "message": "I was charged twice on my invoice and need a refund.",
                    "customer_email": "billing@client.com",
                },
            )
            assert chat_esc.status_code == 200, chat_esc.text
            esc_data = chat_esc.json()
            assert esc_data["requires_escalation"] is True
            assert esc_data["category"] == "billing"
            assert esc_data["priority"] == "high"
            esc_ticket_id = esc_data["ticket_id"]

            # Inspect ticket in Agent Inbox -> check pending draft & SHA-256 reply_hash
            detail_res = await client.get(f"/api/v1/support/tickets/{esc_ticket_id}")
            assert detail_res.status_code == 200
            detail = detail_res.json()
            reply_hash = detail["current_reply_hash"]
            assert reply_hash

            # Attempt approval with tampered hash -> must fail with 409 Conflict
            bad_dec = await client.post(
                f"/api/v1/support/tickets/{esc_ticket_id}/agent-decision",
                json={"approved": True, "reply_hash": "tampered_hash"},
            )
            assert bad_dec.status_code == 409

            # Approve with exact reply_hash and edited reply
            good_dec = await client.post(
                f"/api/v1/support/tickets/{esc_ticket_id}/agent-decision",
                json={
                    "approved": True,
                    "reply_hash": reply_hash,
                    "edited_reply": "We verified the duplicate invoice charge and initiated a full 100% refund.",
                    "comments": "Verified billing ledger",
                },
            )
            assert good_dec.status_code == 200, good_dec.text
            assert good_dec.json()["status"] == "resolved"
            assert any(
                m["sender_type"] == "human_agent" and m["is_approved"] is True
                for m in good_dec.json()["messages"]
            )

            # 4. Vague message -> clarification interrupt -> resume
            chat_vague = await client.post(
                "/api/v1/support/chat",
                json={"message": "It is not working!", "customer_email": "user@client.com"},
            )
            assert chat_vague.status_code == 200
            vague_data = chat_vague.json()
            assert vague_data["status"] == "awaiting_clarification"
            assert len(vague_data["clarifying_questions"]) >= 1

            resumed = await client.post(
                f"/api/v1/support/tickets/{vague_data['ticket_id']}/reply",
                json={
                    "message": "SSO login returns SAML error 401",
                    "clarifications": {"feature": "SSO login", "error": "401"},
                },
            )
            assert resumed.status_code == 200, resumed.text
            assert resumed.json()["status"] != "awaiting_clarification"

            # 5. Analytics check
            analytics = await client.get("/api/v1/support/analytics")
            assert analytics.status_code == 200
            assert analytics.json()["total_tickets"] >= 3
    finally:
        app.dependency_overrides.clear()
        monkeypatch.setenv("LLM_PROVIDER", "ollama")
        get_settings.cache_clear()
        monkeypatch.setattr(deps_mod, "settings", get_settings())
