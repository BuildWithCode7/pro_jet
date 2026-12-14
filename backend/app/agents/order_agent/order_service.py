import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.ecommerce import Order, Product
from app.services.ecommerce_seed import ensure_store_seeded


NON_CANCELLABLE_STATUSES = ("delivered", "cancelled", "refunded", "return_requested")


def serialize_order(order: Order) -> dict[str, Any]:
    """Convert an Order ORM object into a clean, JSON-friendly dictionary."""
    events = list(order.tracking_events or [])
    latest_event = events[-1] if events else None
    return {
        "id": str(order.id),
        "order_number": order.order_number,
        "customer_name": order.customer_name,
        "customer_email": order.customer_email,
        "status": order.status,
        "payment_method": order.payment_method,
        "payment_status": order.payment_status,
        "total_amount": float(order.total_amount),
        "carrier": order.carrier,
        "tracking_number": order.tracking_number,
        "estimated_delivery": order.estimated_delivery,
        "can_cancel": order.status not in NON_CANCELLABLE_STATUSES,
        "latest_event": latest_event,
        "tracking_events": events,
        "items": [
            {
                "sku": item.sku,
                "product_title": item.product_title,
                "product_slug": item.product_slug,
                "quantity": int(item.quantity),
                "unit_price": float(item.unit_price),
                "selected_variant": item.selected_variant,
                "return_window_days": int(item.return_window_days),
                "image_url": item.image_url,
            }
            for item in (order.items or [])
        ],
        "created_at": order.created_at.isoformat() if order.created_at else None,
    }


async def find_order(
    db: AsyncSession,
    organization_id: str | uuid.UUID,
    order_ref: str,
) -> Order | None:
    """Look up a single order by UUID or ORD-... order number."""
    org_uuid = uuid.UUID(str(organization_id))
    await ensure_store_seeded(db, org_uuid)

    stmt = (
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.returns))
        .where(Order.organization_id == org_uuid)
    )
    try:
        oid = uuid.UUID(order_ref.strip())
        stmt = stmt.where(Order.id == oid)
    except ValueError:
        stmt = stmt.where(func.upper(Order.order_number) == order_ref.strip().upper())

    return (await db.execute(stmt)).scalar_one_or_none()


async def list_customer_orders(
    db: AsyncSession,
    organization_id: str | uuid.UUID,
    customer_email: str | None = None,
    limit: int = 6,
) -> list[dict[str, Any]]:
    """Return recent orders for a customer email (or recent store orders when omitted)."""
    org_uuid = uuid.UUID(str(organization_id))
    await ensure_store_seeded(db, org_uuid)

    stmt = (
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.returns))
        .where(Order.organization_id == org_uuid)
        .order_by(Order.created_at.desc())
        .limit(limit)
    )
    if customer_email and customer_email.strip():
        stmt = stmt.where(Order.customer_email.ilike(f"%{customer_email.strip()}%"))

    rows = list((await db.execute(stmt)).scalars().all())
    return [serialize_order(o) for o in rows]


async def cancel_order_record(
    db: AsyncSession,
    organization_id: str | uuid.UUID,
    order_ref: str,
    reason: str = "Cancelled by customer via AI assistant",
) -> tuple[dict[str, Any] | None, str, str]:
    """
    Cancel an order if it has not been delivered/refunded yet, restore product stock,
    and append a tracking event.
    Returns: (serialized_order | None, action_taken, message)
    """
    order = await find_order(db, organization_id, order_ref)
    if not order:
        return None, "not_found", f"Order '{order_ref}' was not found."

    if order.status in NON_CANCELLABLE_STATUSES:
        return (
            serialize_order(order),
            "blocked",
            f"Cannot cancel {order.order_number} because its status is '{order.status}'. Use the Returns & Refund Policy Agent after delivery.",
        )

    now = datetime.now(timezone.utc)
    order.status = "cancelled"
    if order.payment_status == "paid":
        order.payment_status = "refunded"

    # Restore ordered inventory stock
    for item in order.items or []:
        if item.product_id:
            prod = (await db.execute(select(Product).where(Product.id == item.product_id))).scalar_one_or_none()
            if prod:
                prod.stock_qty += item.quantity

    events = list(order.tracking_events or [])
    events.append({
        "status": "cancelled",
        "title": "Order Cancelled by Customer",
        "location": "ShopSphere AI Order Desk",
        "detail": f"Reason: {reason}. {'Refund initiated to original payment method.' if order.payment_status == 'refunded' else 'No charge collected.'}",
        "timestamp": now.isoformat(),
    })
    order.tracking_events = events
    await db.commit()

    refreshed = await find_order(db, organization_id, order.order_number)
    return (
        serialize_order(refreshed or order),
        "cancelled",
        f"Order {order.order_number} has been cancelled and inventory stock restored.",
    )
