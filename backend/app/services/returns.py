import uuid
from datetime import datetime, timezone
from typing import Any
from app.models.ecommerce import Order, ReturnRequest
from app.services.inventory import claim_order


def serialize_return_request(ret: ReturnRequest) -> dict[str, Any]:
    return {
        "id": str(ret.id),
        "order_number": ret.order_number,
        "customer_email": ret.customer_email,
        "reason": ret.reason,
        "resolution_type": ret.resolution_type,
        "comments": ret.comments,
        "status": ret.status,
        "refund_amount": float(ret.refund_amount),
        "created_at": ret.created_at.isoformat() if ret.created_at else None,
    }


def evaluate_return_eligibility(order: Order) -> dict[str, Any]:
    """Check status, open return requests, and item return window days cleanly."""
    if order.returns:
        latest = order.returns[0]
        return {
            "eligible": False,
            "eligibility_status": "already_requested",
            "reason": f"A return request ({latest.resolution_type}, status: {latest.status}) already exists for {order.order_number}.",
            "window_days": 30,
            "days_remaining": 0,
            "refund_amount": float(latest.refund_amount),
            "existing_return": serialize_return_request(latest),
        }

    if order.status != "delivered":
        return {
            "eligible": False,
            "eligibility_status": "ineligible",
            "reason": f"Returns can only be requested for delivered orders (current status: '{order.status}'). Use Order Tracking/Cancellation before delivery.",
            "window_days": 30,
            "days_remaining": 0,
            "refund_amount": float(order.total_amount),
        }

    now = datetime.now(timezone.utc)
    created = order.created_at
    if created and created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)

    days_since_order = max(0, (now - created).days) if created else 0
    item_windows = [int(item.return_window_days) for item in (order.items or []) if item.return_window_days is not None]
    min_window = min(item_windows) if item_windows else 30
    days_remaining = min_window - days_since_order

    if days_remaining < 0:
        return {
            "eligible": False,
            "eligibility_status": "ineligible",
            "reason": f"The {min_window}-day return window for {order.order_number} expired {abs(days_remaining)} day(s) ago.",
            "window_days": min_window,
            "days_remaining": 0,
            "refund_amount": float(order.total_amount),
        }

    return {
        "eligible": True,
        "eligibility_status": "eligible",
        "reason": f"Order {order.order_number} is delivered and within its {min_window}-day return window ({days_remaining} day(s) left).",
        "window_days": min_window,
        "days_remaining": days_remaining,
        "refund_amount": float(order.total_amount),
    }


async def request_return(db, order, reason, res_type, comments):
    await claim_order(db, order, "return_requested")
    ret = ReturnRequest(
        id=uuid.uuid4(),
        organization_id=order.organization_id,
        order_id=order.id,
        order_number=order.order_number,
        customer_email=order.customer_email,
        reason=reason.strip() or "Customer requested return",
        resolution_type=res_type,
        comments=comments,
        status="requested",
        refund_amount=float(order.total_amount),
    )
    db.add(ret)

    now = datetime.now(timezone.utc)
    order.status = "return_requested"
    events = list(order.tracking_events or [])
    events.append({
        "status": "return_requested",
        "title": f"{res_type.title()} Requested",
        "location": "ShopSphere Returns Desk",
        "detail": f"Reason: {ret.reason}. Pickup scheduled within 48 hours.",
        "timestamp": now.isoformat(),
    })
    order.tracking_events = events

    await db.commit()
    await db.refresh(ret)
    return ret
