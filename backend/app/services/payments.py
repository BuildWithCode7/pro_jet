from datetime import datetime, timezone

import httpx
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.database import get_db
from app.models.ecommerce import Order, PaymentSession
from app.services.inventory import cancel_purchase, claim_order


async def stripe_post(path, data, key):
    headers = {"Authorization": f"Bearer {get_settings().STRIPE_SECRET_KEY}", "Idempotency-Key": key}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post("https://api.stripe.com/v1/" + path, data=data, headers=headers)
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(502, "Payment provider unavailable") from exc


async def open_session(db, order):
    base = get_settings().STOREFRONT_URL.rstrip("/")
    session = await stripe_post("checkout/sessions", {
        "mode": "payment", "payment_method_types[0]": "card",
        "success_url": base + "/orders", "cancel_url": base + "/orders",
        "client_reference_id": str(order.id),
        "line_items[0][price_data][currency]": "usd",
        "line_items[0][price_data][unit_amount]": round(order.total_amount * 100),
        "line_items[0][price_data][product_data][name]": order.order_number,
        "line_items[0][quantity]": 1,
    }, f"checkout-{order.id}")
    db.add(PaymentSession(order_id=order.id, session_id=session["id"]))
    return session["url"]


async def refund(db, order):
    session = await db.get(PaymentSession, order.id)
    if not session or not session.intent:
        raise HTTPException(409, "Payment requires manual reconciliation")
    result = await stripe_post("refunds", {"payment_intent": session.intent}, f"refund-{order.id}")
    if result["status"] not in {"succeeded", "pending"}:
        raise HTTPException(502, "Refund requires review")
    return "refunded" if result["status"] == "succeeded" else "refund_pending"


async def stripe_event(request: Request, db=Depends(get_db)):
    settings = get_settings()
    if settings.demo:
        raise HTTPException(404)
    import stripe
    try:
        event = stripe.Webhook.construct_event(
            await request.body(), request.headers.get("stripe-signature", ""), settings.STRIPE_WEBHOOK_SECRET
        )
    except (ValueError, stripe.SignatureVerificationError):
        raise HTTPException(400, "Invalid payment event")
    await process_event(db, event["type"], event["data"]["object"])
    return {"received": True}


async def process_event(db, kind, obj):
    if kind == "refund.updated":
        payment = await db.scalar(select(PaymentSession).where(PaymentSession.intent == obj["payment_intent"]))
        if payment:
            order = await db.get(Order, payment.order_id, with_for_update=True)
            if order.payment_status == "refund_pending" and obj["amount"] == round(order.total_amount * 100):
                order.payment_status = {"succeeded": "refunded", "failed": "refund_failed",
                                        "canceled": "refund_failed"}.get(obj["status"], "refund_pending")
                await db.commit()
        return
    if kind not in {"checkout.session.completed", "checkout.session.expired"}:
        return
    payment = await db.scalar(select(PaymentSession).where(PaymentSession.session_id == obj["id"]))
    if not payment:
        return
    order = await db.scalar(select(Order).where(Order.id == payment.order_id)
                            .options(selectinload(Order.items)).with_for_update())
    if order.payment_status != "pending_payment":
        return
    if kind == "checkout.session.expired":
        await cancel_purchase(db, order, "Payment session expired", expired=True)
        return
    if (obj["payment_status"] != "paid" or obj["currency"] != "usd"
            or obj["amount_total"] != round(order.total_amount * 100)
            or obj["client_reference_id"] != str(order.id) or not obj["payment_intent"]):
        raise HTTPException(409, "Payment mismatch")
    await claim_order(db, order, "placed")
    payment.intent = obj["payment_intent"]
    order.payment_status = "paid"
    order.tracking_events = [{"status": "placed", "title": "Payment confirmed",
                              "location": "ShopSphere", "detail": "Order received",
                              "timestamp": datetime.now(timezone.utc).isoformat()}]
    await db.commit()
