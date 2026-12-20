from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy import update
from app.models.ecommerce import Order, Product
from app.config import get_settings


async def claim_order(db, order, status):
    result = await db.execute(update(Order).where(
        Order.id == order.id, Order.status == order.status,
        Order.payment_status == order.payment_status,
    ).values(status=status))
    if result.rowcount != 1:
        raise HTTPException(409, "Order changed. Refresh and try again.")


async def reserve_stock(db, products, quantities):
    for key in sorted(quantities):
        quantity = quantities[key]
        result = await db.execute(update(Product).where(
            Product.id == key, Product.stock_qty >= quantity,
            Product.price == products[key].price,
        ).values(stock_qty=Product.stock_qty - quantity))
        if result.rowcount != 1:
            raise HTTPException(409, "Price or stock changed. Refresh your cart.")


async def cancel_purchase(db, order, reason, expired=False):
    if order.payment_status == "pending_payment" and not expired:
        raise HTTPException(409, "Wait for the payment session to complete or expire.")
    await claim_order(db, order, "cancelled")
    now = datetime.now(timezone.utc)
    if order.payment_status == "paid":
        if get_settings().demo:
            order.payment_status = "refunded"
        else:
            from app.services.payments import refund
            order.payment_status = await refund(db, order)
    elif expired:
        order.payment_status = "expired"
    for item in sorted(order.items, key=lambda i: str(i.product_id)):
        if item.product_id:
            await db.execute(update(Product).where(
                Product.id == item.product_id, Product.organization_id == order.organization_id
            ).values(stock_qty=Product.stock_qty + item.quantity))

    events = list(order.tracking_events or [])
    events.append({
        "status": "cancelled",
        "title": "Order Cancelled by Customer",
        "location": "ShopSphere Order Desk",
        "detail": f"Reason: {reason}. {'Refund initiated to original payment method.' if order.payment_status in ('refunded', 'refund_pending') else 'No charge collected.'}",
        "timestamp": now.isoformat(),
    })
    order.tracking_events = events
    await db.commit()

