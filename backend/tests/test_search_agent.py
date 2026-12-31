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


@pytest.mark.parametrize("text,expected", [
    ("gym supplement at the price of 500", (None, 6.25)),
    ("under ₹5,000", (None, 62.5)), ("Rs. 500", (None, 6.25)),
    ("headphones under $70", (None, 70)), ("500g creatine", None),
    ("whey for 2kg", None), ("between 500 and 2k", (6.25, 25)),
    ("under 500", (None, 6.25)), ("under INR 500", (None, 6.25)),
])
def test_indian_budget(text, expected):
    from app.agents.search_agent.shopping import bounds
    assert bounds(text) == expected


async def test_chat_supplement_budget(test_db, monkeypatch):
    async def override():
        yield test_db

    monkeypatch.setitem(app.dependency_overrides, get_db, override)
    monkeypatch.setitem(app.dependency_overrides, get_llm_service, lambda: LLMService(provider="mock"))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        ticket = None

        async def chat(message):
            nonlocal ticket
            r = await client.post("/api/v1/support/chat", json={"message": message, "ticket_id": ticket})
            assert r.status_code == 200, r.text
            result = r.json()
            ticket = result["ticket_id"]
            return result

        for msg in ["get me a gym supllement at the price of 500", "any"]:
            result = await chat(msg)
            assert result["matched_products"] == []
            assert "₹500" in result["reply"]
            assert result["status"] == "resolved"
        result = await chat("under ₹4,000")
        cards = result["matched_products"]
        assert 1 <= len(cards) <= 3
        for idx, item in enumerate(cards, 1):
            assert item["category"] == "Workout Supplements"
            assert item["price"] * 80 <= 4000
            assert f"{idx}. {item['title']}" in result["reply"]
        assert not (await chat("500"))["matched_products"]
        result = await chat("yes")
        prices = [item["price"] for item in result["matched_products"]]
        assert prices and prices == sorted(prices)


async def test_weight_gain_products_before_question(test_db, monkeypatch):
    async def override():
        yield test_db

    monkeypatch.setitem(app.dependency_overrides, get_db, override)
    monkeypatch.setitem(app.dependency_overrides, get_llm_service, lambda: LLMService(provider="mock"))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        data = (await client.post("/api/v1/support/chat", json={
            "message": "i want to increase weight tell me what to do"
        })).json()
        assert data["matched_products"] and data["reply"].endswith("?")
        for item in data["matched_products"]:
            assert item["stock_qty"] > 0 and "whey" in item["title"].lower()
            assert data["reply"].index(item["title"]) < data["reply"].index("?")
        next_turn = (await client.post("/api/v1/support/chat", json={
            "message": "500", "ticket_id": data["ticket_id"]
        })).json()
        assert not next_turn["matched_products"]
        assert "₹500" in next_turn["reply"]


async def test_chat_fast_paths_without_provider(test_db, monkeypatch):
    async def override():
        yield test_db

    monkeypatch.setitem(app.dependency_overrides, get_db, override)
    monkeypatch.setitem(app.dependency_overrides, get_llm_service, lambda: object())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        for message, category in [("Hi!", "greeting"), ("Show me a blue shirt under Rs 5000", "product_search")]:
            response = await client.post("/api/v1/support/chat", json={"message": message})
            assert response.status_code == 200, response.text
            data = response.json()
            assert data["category"] == category and data["reply"]
            if category == "product_search":
                assert data["matched_products"]
                assert all(p["price"] * 80 <= 5000 for p in data["matched_products"])


def test_catalog_fast_path_respects_constraints():
    from app.agents.search_agent.shopping import direct_query

    q = direct_query("Find me black hoodies size XL under ₹5,000")
    assert (q.product_type, q.color, q.size, q.max_price) == ("hoodie", "black", "XL", 62.5)
    for message in ["return my shirt", "cancel my laptop order", "blue shirt without buttons",
                    "I want a refund for headphones", "phone under 5000 with 5G"]:
        assert direct_query(message) is None


async def test_gemini_loads_once_on_demand(monkeypatch):
    import asyncio
    from app.llm.base import GeminiFreeLLMProvider

    created = []
    provider = GeminiFreeLLMProvider("test", "test-key")
    monkeypatch.setattr(provider, "_build_client", lambda: created.append(object()) or created[-1])
    assert provider._client is None
    first, second = await asyncio.gather(provider._get_client(), provider._get_client())
    assert len(created) == 1 and first is second


async def test_semantic_search_reuses_triage_filters():
    from app.agents.search_agent.search_nodes import SearchNodes

    result = await SearchNodes(db=None, llm=object()).parse_query_node({
        "user_query": "Suggest a shirt for an office party under Rs 5000",
        "triage_filters": {"product_type": "shirt", "max_price": 5000},
    })
    assert result["parsed_query"]["product_type"] == "shirt"
    assert result["parsed_query"]["max_price"] == 62.5


async def test_shopping_refinements_across_turns(test_db, monkeypatch):
    async def override():
        yield test_db

    monkeypatch.setitem(app.dependency_overrides, get_db, override)
    monkeypatch.setitem(app.dependency_overrides, get_llm_service, lambda: object())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        ticket = None

        async def chat(message):
            nonlocal ticket
            response = await client.post("/api/v1/support/chat", json={"message": message, "ticket_id": ticket})
            assert response.status_code == 200, response.text
            result = response.json()
            ticket = result["ticket_id"]
            assert result["status"] == "resolved"
            return result

        first = await chat("can u find me a black pant of 32 size")
        assert first["matched_products"]
        low = await chat("at ptice  of 1500")
        assert low["matched_products"] and "₹1,500" in low["reply"]
        for product in low["matched_products"]:
            assert "Black" in product["title"] and "32W" in product["variants"][0]["options"]
            assert product["price"] * 80 <= 1500
        too_low = await chat("under 500")
        assert not too_low["matched_products"] and "black pants in size 32" in too_low["reply"]
        raised = await chat("make it 5000")
        assert "₹5,000" in raised["reply"] and raised["matched_products"]
        blue = await chat("show me blue instead")
        assert blue["matched_products"] and "₹5,000" in blue["reply"]
        for p in blue["matched_products"]:
            assert p["availability_status"] == "available"
            assert p["price"] * 80 <= 5000
            assert "32W" in p["variants"][0]["options"]
        assert not (await chat("size 48"))["matched_products"]
        assert (await chat("show me laptops"))["matched_products"]


def test_refinements_and_intent_boundaries():
    from app.agents.search_agent.shopping import direct_query

    previous = direct_query("mujhe kala pant 32 size chahiye").model_dump()
    q = direct_query("blue size 34 5000 ke andar", previous)
    assert (q.product_type, q.color, q.size, q.max_price) == ("pants", "blue", "34", 62.5)
    assert direct_query("cancel my order", previous) is None
    assert direct_query("return my black pants", previous) is None
    assert direct_query("order status 1500", previous) is None


async def test_semantic_refinement_preserves_price_and_size():
    from app.agents.search_agent.search_nodes import SearchNodes

    result = await SearchNodes(db=None, llm=object()).parse_query_node({
        "user_query": "Could we go with something in olive instead?",
        "refinement": True,
        "parsed_query": {"product_type": "hoodie", "size": "L", "color": "red", "max_price": 60},
        "triage_filters": {"color": "olive", "max_price": 4800},
    })
    q = result["parsed_query"]
    assert (q["product_type"], q["size"], q["color"], q["max_price"]) == ("hoodie", "L", "olive", 60)
