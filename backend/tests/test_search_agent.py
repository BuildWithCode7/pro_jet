import httpx
import pytest

from app.config import get_settings
from app.database import get_db
from app.dependencies import get_llm_service
from app.llm.base import LLMService
from app.main import app


@pytest.mark.asyncio
async def test_search_agent_exact_partial_oos_clarification_and_chat_routing(
    test_db, monkeypatch
):
    """
    Verify Agent #1 (Product Search & Availability Agent):
    1. Exact match extraction (type + color + size + max_price) & live stock count
    2. Partial match when requested size/color isn't carried (returns in-stock alternatives)
    3. Out-of-stock awareness when stock_qty == 0
    4. LangGraph interrupt() clarification when query gives zero item details -> resume
    5. Unified /api/v1/support/chat delegates product searches directly to Search Agent
    """
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    get_settings.cache_clear()

    from app import dependencies as deps_mod
    monkeypatch.setattr(deps_mod, "settings", get_settings())

    async def override_get_db():
        yield test_db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_llm_service] = lambda: LLMService(provider="mock")

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Exact multi-attribute search: burgundy hoodie size L under $70
            r1 = await client.post(
                "/api/v1/agents/search",
                json={"query": "Do you have a burgundy cotton hoodie in size L under $70?"},
            )
            assert r1.status_code == 200, r1.text
            d1 = r1.json()
            assert d1["availability_verdict"] == "available"
            assert d1["exact_count"] >= 1
            assert d1["parsed_query"]["color"] == "burgundy"
            assert d1["parsed_query"]["size"] == "L"
            assert d1["parsed_query"]["max_price"] == 70.0
            top1 = d1["matches"][0]
            assert top1["sku"] == "FA-HD-320"
            assert top1["stock_qty"] > 0
            assert top1["availability_status"] == "available"

            # 2. Missing variant / size -> partial match explaining diff
            r2 = await client.post(
                "/api/v1/agents/search",
                json={"query": "Looking for insulated puffer jacket in size XXXL"},
            )
            assert r2.status_code == 200, r2.text
            d2 = r2.json()
            assert d2["availability_verdict"] == "partial_match"
            assert d2["partial_count"] >= 1
            assert any("XXXL" in miss for miss in d2["matches"][0]["missing_attributes"])

            # 3. Out-of-stock item reporting
            oos_patch = await client.patch(
                "/api/v1/store/products/creapure-creatine-monohydrate/stock",
                json={"stock_qty": 0},
            )
            assert oos_patch.status_code == 200
            r3 = await client.post(
                "/api/v1/agents/search",
                json={"query": "Search MuscleLab creatine 500g unflavored"},
            )
            assert r3.status_code == 200, r3.text
            d3 = r3.json()
            assert any(
                m["slug"] == "creapure-creatine-monohydrate"
                and m["availability_status"] == "out_of_stock"
                and m["stock_qty"] == 0
                for m in d3["matches"]
            )

            # Restore stock
            await client.patch(
                "/api/v1/store/products/creapure-creatine-monohydrate/stock",
                json={"stock_qty": 66},
            )

            # 4. Ambiguous query -> LangGraph interrupt() clarification -> resume
            r4 = await client.post(
                "/api/v1/agents/search",
                json={"query": "check stock"},
            )
            assert r4.status_code == 200, r4.text
            d4 = r4.json()
            assert d4["status"] == "awaiting_clarification"
            assert d4["availability_verdict"] == "clarification_needed"
            assert d4["clarifying_question"]

            r4_resumed = await client.post(
                "/api/v1/agents/search",
                json={
                    "query": "digital blood pressure monitor",
                    "thread_id": d4["thread_id"],
                    "clarifications": {"product_details": "digital blood pressure monitor"},
                },
            )
            assert r4_resumed.status_code == 200, r4_resumed.text
            d4_done = r4_resumed.json()
            assert d4_done["status"] == "resolved"
            assert d4_done["availability_verdict"] == "available"
            assert any(m["sku"] == "HL-BP-101" for m in d4_done["matches"])

            # 5. Unified /support/chat routes product search directly to Search Agent
            chat_res = await client.post(
                "/api/v1/support/chat",
                json={
                    "message": "Looking for black wireless ANC headphones under $200",
                    "customer_email": "shopper@example.com",
                },
            )
            assert chat_res.status_code == 200, chat_res.text
            c_data = chat_res.json()
            assert c_data["category"] == "product_search"
            assert c_data["status"] == "resolved"
            assert c_data["requires_escalation"] is False
            assert len(c_data["matched_products"]) >= 1
            assert c_data["matched_products"][0]["sku"] == "EL-HD-901"
    finally:
        app.dependency_overrides.clear()
        monkeypatch.setenv("LLM_PROVIDER", "ollama")
        get_settings.cache_clear()
        monkeypatch.setattr(deps_mod, "settings", get_settings())
