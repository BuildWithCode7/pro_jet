import httpx
import pytest
from sqlalchemy import select

from app.config import get_settings
from app.database import get_db
from app.dependencies import get_chat_model, get_llm_service
from app.llm.base import LLMService
from app.llm.chat_model import create_chat_model
from app.main import app
from app.models.ecommerce import Product


@pytest.mark.asyncio
async def test_order_and_returns_agents_end_to_end(test_db, monkeypatch):
    """
    Verify Agent #2 (Order Tracking & Cancellation), Agent #3 (Returns & Refund Policy),
    Supervisor multi-agent routing, and /support/chat delegation.
    """
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    get_settings.cache_clear()

    from app import dependencies as deps_mod
    monkeypatch.setattr(deps_mod, "settings", get_settings())

    async def override_get_db():
        yield test_db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_llm_service] = lambda: LLMService(provider="mock")
    app.dependency_overrides[get_chat_model] = lambda: create_chat_model(provider="mock")

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Track order ORD-2026-1003
            r_track = await client.post(
                "/api/v1/agents/orders",
                json={"query": "Track order ORD-2026-1003"},
            )
            assert r_track.status_code == 200, r_track.text
            d_track = r_track.json()
            assert d_track["status"] == "resolved"
            assert d_track["action_taken"] == "tracked"
            assert d_track["order"]["order_number"] == "ORD-2026-1003"
            assert d_track["order"]["status"] == "shipped"

            # 2. List recent orders
            r_list = await client.post(
                "/api/v1/agents/orders",
                json={"query": "List my recent orders"},
            )
            assert r_list.status_code == 200, r_list.text
            assert r_list.json()["action_taken"] == "listed"
            assert len(r_list.json()["orders"]) >= 4

            # Record pre-cancel stock of item inside ORD-2026-1004
            tkl_before = (
                await test_db.execute(select(Product).where(Product.slug == "keycraft-mech-pro-tkl"))
            ).scalar_one().stock_qty

            # 3. Cancel order ORD-2026-1004 -> HITL confirmation interrupt -> confirm
            r_cancel_pause = await client.post(
                "/api/v1/agents/orders",
                json={"query": "Cancel order ORD-2026-1004 because I ordered the wrong item"},
            )
            assert r_cancel_pause.status_code == 200, r_cancel_pause.text
            d_pause = r_cancel_pause.json()
            assert d_pause["status"] == "awaiting_confirmation"
            assert d_pause["action_taken"] == "confirmation_required"

            r_cancel_confirm = await client.post(
                "/api/v1/agents/orders",
                json={"query": "confirm", "thread_id": d_pause["thread_id"], "confirm": True},
            )
            assert r_cancel_confirm.status_code == 200, r_cancel_confirm.text
            d_done = r_cancel_confirm.json()
            assert d_done["status"] == "resolved"
            assert d_done["action_taken"] == "cancelled"
            assert d_done["order"]["status"] == "cancelled"

            tkl_after = (
                await test_db.execute(select(Product).where(Product.slug == "keycraft-mech-pro-tkl"))
            ).scalar_one().stock_qty
            assert tkl_after == tkl_before + 1

            # 4. Cannot cancel delivered order ORD-2026-1002
            r_blocked = await client.post(
                "/api/v1/agents/orders",
                json={"query": "Cancel order ORD-2026-1002", "confirm": True},
            )
            assert r_blocked.status_code == 200
            assert r_blocked.json()["action_taken"] == "blocked"

            # 5. Returns Agent: general policy check
            r_policy = await client.post(
                "/api/v1/agents/returns",
                json={"query": "What is ShopSphere's return and refund policy?"},
            )
            assert r_policy.status_code == 200, r_policy.text
            assert r_policy.json()["eligibility_status"] == "policy_answered"
            assert "pickup_sla" in r_policy.json()["policy_summary"]

            # 6. Returns Agent: ineligible on un-delivered ORD-2026-1003
            r_inelig = await client.post(
                "/api/v1/agents/returns",
                json={"query": "Check return eligibility for order ORD-2026-1003"},
            )
            assert r_inelig.status_code == 200
            assert r_inelig.json()["eligibility_status"] == "ineligible"

            # 7. Returns Agent: eligible on delivered ORD-2026-1002
            r_elig = await client.post(
                "/api/v1/agents/returns",
                json={"query": "Check return eligibility for order ORD-2026-1002"},
            )
            assert r_elig.status_code == 200
            assert r_elig.json()["eligibility_status"] == "eligible"

            # 8. Returns Agent: create replacement on ORD-2026-1002 -> HITL confirmation -> confirm
            r_ret_pause = await client.post(
                "/api/v1/agents/returns",
                json={"query": "Start a replacement for ORD-2026-1002 because wrong size"},
            )
            assert r_ret_pause.status_code == 200, r_ret_pause.text
            assert r_ret_pause.json()["status"] == "awaiting_confirmation"

            r_ret_confirm = await client.post(
                "/api/v1/agents/returns",
                json={
                    "query": "confirm return",
                    "thread_id": r_ret_pause.json()["thread_id"],
                    "confirm": True,
                },
            )
            assert r_ret_confirm.status_code == 200, r_ret_confirm.text
            ret_data = r_ret_confirm.json()
            assert ret_data["status"] == "resolved"
            assert ret_data["eligibility_status"] == "return_created"
            assert ret_data["return_record"]["resolution_type"] == "replacement"
            assert ret_data["order"]["status"] == "return_requested"

            # 9. Supervisor API routes cleanly to order_agent & returns_agent
            sup_ord = await client.post(
                "/api/v1/agents/supervisor",
                json={"query": "Where is ORD-2026-1001 right now?"},
            )
            assert sup_ord.status_code == 200, sup_ord.text
            assert sup_ord.json()["active_agent"] == "order_agent"
            assert sup_ord.json()["order"]["order_number"] == "ORD-2026-1001"

            sup_ret = await client.post(
                "/api/v1/agents/supervisor",
                json={"query": "What is the refund policy and return window?"},
            )
            assert sup_ret.status_code == 200, sup_ret.text
            assert sup_ret.json()["active_agent"] == "returns_agent"

            # 10. Unified /support/chat delegates order & return queries without false escalation
            chat_ord = await client.post(
                "/api/v1/support/chat",
                json={"message": "Track order ORD-2026-1001", "customer_email": "shopper@example.com"},
            )
            assert chat_ord.status_code == 200, chat_ord.text
            assert chat_ord.json()["category"] == "order_tracking"
            assert chat_ord.json()["requires_escalation"] is False

            chat_ret = await client.post(
                "/api/v1/support/chat",
                json={"message": "What is your return policy?", "customer_email": "shopper@example.com"},
            )
            assert chat_ret.status_code == 200, chat_ret.text
            assert chat_ret.json()["category"] == "returns_refund"
            assert chat_ret.json()["requires_escalation"] is False
    finally:
        app.dependency_overrides.clear()
        monkeypatch.setenv("LLM_PROVIDER", "ollama")
        get_settings.cache_clear()
        monkeypatch.setattr(deps_mod, "settings", get_settings())


async def test_widget_order_number_and_cancellation(test_db, monkeypatch):
    from app.models.ecommerce import Order
    from app.models.user import User
    from app.services.ecommerce_seed import ensure_store_seeded

    org = await test_db.scalar(select(User.organization_id))
    await ensure_store_seeded(test_db, org)
    order = await test_db.scalar(select(Order).where(Order.order_number == "ORD-2026-1004"))
    ref = "ORD-2026-0123456789ABCDEF"
    order.order_number = ref
    before = order.status
    await test_db.commit()

    async def override_db():
        yield test_db

    async def no_model(*args, **kwargs):
        pytest.fail("Explicit order commands must not depend on a model")

    monkeypatch.setattr(LLMService, "generate_structured", no_model)
    monkeypatch.setitem(app.dependency_overrides, get_db, override_db)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        ticket = None

        async def send(message):
            nonlocal ticket
            response = await client.post("/api/v1/support/chat", json={
                "message": message, "ticket_id": ticket, "customer_email": "widget.visitor@example.com",
            })
            assert response.status_code == 200, response.text
            data = response.json()
            ticket = data["ticket_id"]
            return data

        assert (await send(ref.lower()))["order_info"]["status"] == before
        assert (await send("track it"))["order_info"]["order_number"] == ref
        assert f"confirm cancel {ref}" in (await send("cancel it"))["reply"]
        await test_db.refresh(order)
        assert order.status == before
        assert (await send("i want to cancel order"))["status"] == "awaiting_clarification"
        assert f"confirm cancel {ref}" in (await send(ref))["reply"]
        await test_db.refresh(order)
        assert order.status == before
        assert (await send(f"confirm cancel {ref}"))["order_info"]["status"] == "cancelled"
