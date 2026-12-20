import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import select, update

from app.config import Settings
from app.models.ecommerce import Order, PaymentSession, Product
from app.models.user import User
from app.services.checkout import calculate_totals
from app.services.ecommerce_seed import ensure_store_seeded
from app.services.inventory import claim_order, reserve_stock
from app.services.payments import process_event
from app.services.returns import evaluate_return_eligibility


@pytest.mark.parametrize("subtotal,code,total", [
    (50, None, 54), (50, "WELCOME10", 55.59), (300, "SAVE50", 270),
    (10, "FREESHIP", 10.80), (10.05, "WELCOME10", 16.75),
])
def test_quote(subtotal, code, total):
    assert calculate_totals(subtotal, code)["total_amount"] == total


@pytest.mark.parametrize("code", ["SAVE50", "UNKNOWN"])
def test_invalid_coupon(code):
    with pytest.raises(HTTPException):
        calculate_totals(299.99, code)


def test_production_rejects_demo_settings():
    with pytest.raises(RuntimeError):
        Settings(_env_file=None, APP_ENV="production", ALLOW_DEV_AUTO_AUTH=True).validate_deployment()


def test_expired_return():
    order = SimpleNamespace(returns=[], status="delivered", total_amount=9, order_number="ORD-1",
                            created_at=datetime.now(timezone.utc) - timedelta(days=8),
                            items=[SimpleNamespace(return_window_days=7)])
    assert not evaluate_return_eligibility(order)["eligible"]


async def test_stale_stock_and_cancellation(test_db):
    org = await test_db.scalar(select(User.organization_id))
    await ensure_store_seeded(test_db, org)
    product = await test_db.scalar(select(Product))
    await test_db.execute(update(Product).where(Product.id == product.id).values(stock_qty=0)
                          .execution_options(synchronize_session=False))
    with pytest.raises(HTTPException) as exc:
        await reserve_stock(test_db, {product.id: product}, {product.id: 1})
    assert exc.value.status_code == 409
    order = await test_db.scalar(select(Order))
    stale = SimpleNamespace(id=order.id, status=order.status, payment_status=order.payment_status)
    await claim_order(test_db, order, "cancelled")
    with pytest.raises(HTTPException):
        await claim_order(test_db, stale, "cancelled")


@pytest.mark.parametrize("expired", [False, True])
async def test_payment_replay_and_mismatch(test_db, expired):
    org = await test_db.scalar(select(User.organization_id))
    order = Order(id=uuid.uuid4(), order_number="ORD-TEST", organization_id=org,
                  customer_name="Test", customer_email="test@example.org", subtotal=10, total_amount=10,
                  tracking_number="TEST", estimated_delivery="Tomorrow", status="awaiting_payment",
                  payment_status="pending_payment", items=[])
    test_db.add(order)
    await test_db.flush()
    test_db.add(PaymentSession(order_id=order.id, session_id="cs_test"))
    await test_db.commit()
    event = dict(id="cs_test", payment_status="paid", currency="usd", amount_total=999,
                 client_reference_id=str(order.id), payment_intent="pi_test")
    with pytest.raises(HTTPException):
        await process_event(test_db, "checkout.session.completed", event)
    assert order.payment_status == "pending_payment"
    event["amount_total"] = 1000
    kind = "checkout.session.expired" if expired else "checkout.session.completed"
    for _ in range(2):
        await process_event(test_db, kind, event)
    assert order.payment_status == ("expired" if expired else "paid")
    assert len(order.tracking_events) == 1


async def test_provider_failure_does_not_claim_refund(test_db, monkeypatch):
    from app.services import payments
    from app.services.inventory import cancel_purchase
    from app.config import get_settings

    org = await test_db.scalar(select(User.organization_id))
    await ensure_store_seeded(test_db, org)
    order = await test_db.scalar(select(Order).where(Order.payment_status == "paid"))
    order_id = order.id
    before = order.status
    test_db.add(PaymentSession(order_id=order_id, session_id="cs_failure", intent="pi_failure"))
    await test_db.commit()

    async def fail(*args):
        raise HTTPException(502, "Unavailable")

    monkeypatch.setattr(get_settings(), "APP_ENV", "production")
    monkeypatch.setattr(payments, "stripe_post", fail)
    with pytest.raises(HTTPException) as exc:
        await cancel_purchase(test_db, order, "test")
    assert exc.value.status_code == 502
    await test_db.rollback()
    restored = await test_db.get(Order, order_id)
    assert restored.status == before
    assert restored.payment_status == "paid"


async def test_signed_webhook(monkeypatch):
    import hashlib
    import hmac
    import time
    from unittest.mock import AsyncMock
    from app.services import payments
    from app.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "STRIPE_WEBHOOK_SECRET", "whsec_fixture")
    handler = AsyncMock()
    monkeypatch.setattr(payments, "process_event", handler)
    body = b'{"object":"event","type":"checkout.session.completed","data":{"object":{"id":"cs_fixture"}}}'
    stamp = int(time.time())
    digest = hmac.new(b"whsec_fixture", f"{stamp}.".encode() + body, hashlib.sha256).hexdigest()
    request = SimpleNamespace(body=AsyncMock(return_value=body), headers={"stripe-signature": f"t={stamp},v1={digest}"})
    await payments.stripe_event(request, db=None)
    handler.assert_awaited_once()
    request.body.return_value = body + b" "
    with pytest.raises(HTTPException) as exc:
        await payments.stripe_event(request, db=None)
    assert exc.value.status_code == 400
    handler.assert_awaited_once()


async def test_last_unit_race(tmp_path):
    import asyncio
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from app.database import Base
    from app.models.user import Organization

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'inventory.db'}")
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with sessions() as db:
            org = Organization(id=uuid.uuid4(), name="ShopSphere race test")
            db.add(org)
            await db.flush()
            await ensure_store_seeded(db, org.id)
            product = await db.scalar(select(Product))
            product.stock_qty = 1
            await db.commit()

        async def buy():
            async with sessions() as db:
                try:
                    await reserve_stock(db, {product.id: product}, {product.id: 1})
                    await db.commit()
                    return 200
                except HTTPException as exc:
                    await db.rollback()
                    return exc.status_code

        assert sorted(await asyncio.gather(buy(), buy())) == [200, 409]
        async with sessions() as db:
            assert (await db.get(Product, product.id)).stock_qty == 0
    finally:
        await engine.dispose()
