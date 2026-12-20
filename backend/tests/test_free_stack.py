import json
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import select

from app.agents.support_schemas import TicketTriage
from app.config import get_settings
from app.dependencies import get_current_user
from app.llm.base import (
    LLMConfigurationError,
    LLMProviderError,
    LLMQuotaExceededError,
    LLMService,
    OllamaLLMProvider,
)
from app.main import app
from app.models.source import SourceChunk
from app.models.user import Organization, User
from app.services import ingestion as ingestion_mod
from app.services.embeddings import EmbeddingService
from app.services.storage import StorageConfigError, StorageQuotaError, StorageService
from app.tools.retrieval import search_knowledge_base


def test_app_starts_and_healthcheck_without_paid_keys(monkeypatch):
    """Verify FastAPI app starts cleanly with zero OpenAI/AWS/paid Langfuse keys."""
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("AWS_ACCESS_KEY_ID", raising=False)
    get_settings.cache_clear()

    settings = get_settings()
    assert settings.LLM_PROVIDER == "ollama"
    assert settings.STORAGE_BACKEND == "local"
    assert settings.LANGFUSE_ENABLED is False

    from sqlalchemy.ext.asyncio import create_async_engine
    monkeypatch.setattr("app.main.engine", create_async_engine("sqlite+aiosqlite:///:memory:"))
    with TestClient(app) as client:
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "healthy"


def test_default_llm_provider_is_ollama_and_no_silent_paid_fallback(monkeypatch):
    """Verify default LLMService targets local Ollama and never falls back to OpenAI."""
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("LLM_MODEL", "llama3.2")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OLLAMA_API_KEY", raising=False)
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434")
    get_settings.cache_clear()

    svc = LLMService()
    assert svc.provider_name == "ollama"
    assert isinstance(svc.adapter, OllamaLLMProvider)
    assert svc.model == "llama3.2"
    assert svc.adapter.base_url == "http://localhost:11434"

    # When OLLAMA_API_KEY is configured without changing local URL, routes to Ollama Cloud
    monkeypatch.setenv("OLLAMA_API_KEY", "test-cloud-key")
    get_settings.cache_clear()
    cloud_svc = LLMService()
    assert isinstance(cloud_svc.adapter, OllamaLLMProvider)
    assert cloud_svc.adapter.base_url == "https://ollama.com"
    assert cloud_svc.adapter.model == "glm-5.3-flash:cloud"

    # Restore clean settings
    monkeypatch.delenv("OLLAMA_API_KEY", raising=False)
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_ollama_provider_structured_output_and_error_handling():
    """Verify Ollama HTTP structured JSON parsing and explicit failure when unreachable."""
    triage_payload = {
        "category": "order",
        "priority": "medium",
        "sentiment": "neutral",
        "summary": "Customer asking about order status",
        "needs_clarification": False,
        "clarifying_questions": [],
        "escalation_required": False,
        "escalation_reason": None,
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/chat"
        assert request.headers.get("authorization") == "Bearer test-ollama-key"
        return httpx.Response(
            200,
            json={
                "message": {"content": json.dumps(triage_payload)},
                "prompt_eval_count": 120,
                "eval_count": 45,
            },
        )

    transport = httpx.MockTransport(handler)
    real_async_client = httpx.AsyncClient

    with patch("app.llm.base.httpx.AsyncClient", lambda **kw: real_async_client(transport=transport, timeout=kw.get("timeout"))):
        provider = OllamaLLMProvider(
            model="llama3.2",
            base_url="http://localhost:11434",
            api_key="test-ollama-key",
        )
        res = await provider.generate_structured("Triage message", TicketTriage)
        assert res.value.category == "order"
        assert res.input_tokens == 120
        assert res.output_tokens == 45

    # Verify unreachable Ollama raises clear error (no silent fallback to paid API)
    def fail_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    fail_transport = httpx.MockTransport(fail_handler)
    with patch("app.llm.base.httpx.AsyncClient", lambda **kw: real_async_client(transport=fail_transport, timeout=kw.get("timeout"))):
        provider = OllamaLLMProvider(model="llama3.2", base_url="http://localhost:11434")
        with pytest.raises(LLMProviderError, match="Ollama is not reachable"):
            await provider.generate_structured("Triage message", TicketTriage)


@pytest.mark.asyncio
async def test_gemini_missing_key_and_quota_handling(monkeypatch):
    """Verify Gemini free tier error handling and explicit optional fallback to Ollama only."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    get_settings.cache_clear()

    with pytest.raises(LLMConfigurationError, match="GEMINI_API_KEY is required"):
        LLMService(provider="gemini")

    # Simulate quota exhaustion on Gemini provider
    class QuotaExhaustedFakeAdapter:
        provider_name = "gemini"
        model = "gemini-3.5-flash-lite"

        async def generate_structured(self, prompt, schema):
            raise LLMQuotaExceededError("429 RESOURCE_EXHAUSTED: Gemini quota reached")

        async def generate_text(self, prompt):
            raise LLMQuotaExceededError("429 RESOURCE_EXHAUSTED")

    svc = LLMService(provider="mock")
    svc.adapter = QuotaExhaustedFakeAdapter()
    svc.quota_fallback_provider = None

    with pytest.raises(LLMQuotaExceededError, match="429"):
        await svc.generate_structured("test", TicketTriage)

    # Verify explicit quota fallback to local Ollama when configured
    triage_payload = {
        "category": "technical",
        "priority": "low",
        "sentiment": "positive",
        "summary": "Fallback client check",
        "needs_clarification": False,
        "clarifying_questions": [],
        "escalation_required": False,
        "escalation_reason": None,
    }

    def ollama_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"message": {"content": json.dumps(triage_payload)}})

    real_async_client = httpx.AsyncClient
    svc.quota_fallback_provider = "ollama"
    with patch(
        "app.llm.base.httpx.AsyncClient",
        lambda **kw: real_async_client(transport=httpx.MockTransport(ollama_handler), timeout=kw.get("timeout")),
    ):
        fb_res = await svc.generate_structured("test", TicketTriage)
        assert fb_res.category == "technical"


def test_source_chunk_vector_dimension_matches_sentence_transformers():
    """Verify schema dimension updated from 1536 to 384 for local Sentence Transformers."""
    settings = get_settings()
    assert settings.EMBEDDING_DIM == 384
    col_type = SourceChunk.__table__.c.embedding.type
    if hasattr(col_type, "dim"):
        assert col_type.dim == 384


@pytest.mark.asyncio
async def test_local_sentence_transformer_embeddings_and_dimension_guard(test_db):
    """Verify local SentenceTransformer produces 384-dim vectors and retrieval checks dimensions."""
    embedder = EmbeddingService(model_name="all-MiniLM-L6-v2", expected_dim=384)
    vec = await embedder.embed_text("ShopSphere guarantees 99.9% monthly uptime.")
    assert len(vec) == 384
    assert isinstance(vec[0], float)

    res = await test_db.execute(select(Organization))
    org = res.scalars().first()

    # Mismatched 1536-dim query vector must be rejected to prevent mixing embedding models
    with pytest.raises(ValueError, match="dimension"):
        await search_knowledge_base(
            db=test_db,
            organization_id=org.id,
            query_embedding=[0.1] * 1536,
        )


def test_pdf_parsing_prefers_normal_text_and_triggers_ocr_only_when_scanned(tmp_path):
    """Verify digital PDF skips OCR while scanned PDF triggers OCR hook."""
    # Digital PDF check using generated sample RFP
    sample_pdf = Path("demo_data/Sample_RFP.pdf")
    if sample_pdf.exists():
        with patch.object(ingestion_mod, "_extract_pdf_with_ocr") as ocr_mock:
            pages = ingestion_mod.extract_text_from_pdf(sample_pdf)
            assert len(pages) >= 1
            assert "Global Logistics" in pages[0]["text"]
            ocr_mock.assert_not_called()

    # Scanned/empty-text PDF check
    import fitz

    blank_pdf = tmp_path / "scanned.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(str(blank_pdf))
    doc.close()

    with patch.object(
        ingestion_mod,
        "_extract_pdf_with_ocr",
        return_value=[{"page": 1, "text": "OCR extracted requirement text"}],
    ) as ocr_mock:
        pages = ingestion_mod.extract_text_from_pdf(blank_pdf)
        ocr_mock.assert_called_once()
        assert pages[0]["text"] == "OCR extracted requirement text"


@pytest.mark.asyncio
async def test_supabase_storage_backend_and_size_limit(monkeypatch, tmp_path):
    """Verify local default storage and Supabase Storage REST upload/download + free-tier limit."""
    monkeypatch.setenv("STORAGE_BACKEND", "supabase")
    monkeypatch.setenv("SUPABASE_URL", "https://demo.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "sb-service-key")
    monkeypatch.setenv("STORAGE_BUCKET", "document-operations")
    monkeypatch.setenv("STORAGE_LOCAL_DIR", str(tmp_path))
    monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", "1")
    get_settings.cache_clear()

    uploaded = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            uploaded[request.url.path] = request.content
            return httpx.Response(200, json={"Key": "test/file.txt"})
        if request.method == "GET":
            data = uploaded.get(request.url.path)
            if data is None:
                return httpx.Response(404)
            return httpx.Response(200, content=data)
        return httpx.Response(400)

    storage = StorageService(transport=httpx.MockTransport(handler))
    key = await storage.save_file("uploads/org1/hello.txt", b"free stack bytes")
    assert key == "uploads/org1/hello.txt"

    downloaded = await storage.get_file_bytes("uploads/org1/hello.txt")
    assert downloaded == b"free stack bytes"

    # Verify upload over MAX_UPLOAD_SIZE_MB is blocked cleanly
    with pytest.raises(StorageQuotaError, match="MAX_UPLOAD_SIZE_MB"):
        await storage.save_file("uploads/org1/huge.bin", b"x" * (2 * 1024 * 1024))

    # Restore local defaults in cached settings
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_supabase_auth_verifies_jwt_against_db_user(test_db, monkeypatch):
    """Verify Supabase JWT resolves to authoritative DB user rather than trusting client claims."""
    res = await test_db.execute(select(User))
    db_user = res.scalars().first()

    secret = "supabase-test-jwt-secret"
    monkeypatch.setenv("AUTH_PROVIDER", "supabase")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", secret)
    get_settings.cache_clear()

    token = jwt.encode(
        {
            "sub": "sb-uuid-123",
            "email": db_user.email,
            "aud": "authenticated",
            "role": "authenticated",
        },
        secret,
        algorithm="HS256",
    )

    from app import dependencies as deps_mod
    monkeypatch.setattr(deps_mod, "settings", get_settings())

    resolve_res = await get_current_user(token=token, db=test_db)
    resolved = resolve_res
    assert resolved.id == db_user.id
    assert resolved.organization_id == db_user.organization_id
    assert resolved.role == "approver"

    # Reset settings
    monkeypatch.setenv("AUTH_PROVIDER", "local")
    get_settings.cache_clear()
    monkeypatch.setattr(deps_mod, "settings", get_settings())

def test_gemini_model_selection():
    from app.config import Settings
    settings = Settings(_env_file=None, LLM_MODEL="gemini-2.5-flash", GEMINI_MODEL="gemini-3.5-flash-lite")
    assert settings.resolve_gemini_model() == "gemini-3.5-flash-lite"
    assert settings.resolve_gemini_model("gemini-custom") == "gemini-custom"
