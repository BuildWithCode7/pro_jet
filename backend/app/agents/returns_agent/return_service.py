import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.order_agent.order_service import find_order, serialize_order
from app.config import get_settings
from app.models.ecommerce import Order, ReturnRequest
from app.tools.retrieval import search_knowledge_base


DEFAULT_RETURN_POLICY = {
    "standard_window_days": "14-30 days depending on product category (see item return window)",
    "pickup_sla": "Free doorstep pickup scheduled within 48 hours of return approval",
    "refund_timeline": "Refund processed to original payment method within 3-5 business days after pickup verification",
    "replacement_option": "Instant free replacement available for damaged, defective, or wrong-size deliveries",
}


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


async def submit_return_request(
    db: AsyncSession,
    organization_id: str | uuid.UUID,
    order_ref: str,
    reason: str = "Customer requested return via AI assistant",
    resolution_type: str = "refund",
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, str, str]:
    """
    Create a ReturnRequest for an eligible delivered order and update order tracking.
    Returns: (order_dict | None, return_dict | None, eligibility_status, message)
    """
    order = await find_order(db, organization_id, order_ref)
    if not order:
        return None, None, "not_found", f"Order '{order_ref}' was not found."

    check = evaluate_return_eligibility(order)
    if not check["eligible"]:
        return (
            serialize_order(order),
            check.get("existing_return"),
            check["eligibility_status"],
            check["reason"],
        )

    res_type = "replacement" if "replace" in resolution_type.lower() or "exchange" in resolution_type.lower() else "refund"
    ret = ReturnRequest(
        id=uuid.uuid4(),
        organization_id=uuid.UUID(str(organization_id)),
        order_id=order.id,
        order_number=order.order_number,
        customer_email=order.customer_email,
        reason=reason.strip() or "Customer requested return",
        resolution_type=res_type,
        comments="Created by ShopSphere Returns & Refund Policy Agent",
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
        "location": "ShopSphere AI Returns Desk",
        "detail": f"Reason: {ret.reason}. Pickup scheduled within 48 hours.",
        "timestamp": now.isoformat(),
    })
    order.tracking_events = events

    await db.commit()
    await db.refresh(ret)
    refreshed_order = await find_order(db, organization_id, order.order_number)
    return (
        serialize_order(refreshed_order or order),
        serialize_return_request(ret),
        "return_created",
        f"{res_type.title()} request created for {order.order_number} (amount: ${order.total_amount:.2f}). Pickup scheduled within 48 hours.",
    )


async def get_return_policy_info(
    db: AsyncSession,
    organization_id: str | uuid.UUID,
    embedder=None,
) -> dict[str, Any]:
    """Combine ShopSphere store policy rules with any uploaded KB policy excerpts."""
    settings = get_settings()
    query_text = "return refund replacement policy window days pickup"
    emb = await embedder(query_text) if embedder else None
    chunks = await search_knowledge_base(
        db=db,
        organization_id=str(organization_id),
        query_text=query_text,
        query_embedding=emb,
        limit=3,
        embedding_model=settings.EMBEDDING_MODEL,
    )
    return {
        **DEFAULT_RETURN_POLICY,
        "kb_excerpts": [
            {"source_title": c.get("source_title"), "content": c.get("content", "")[:240]}
            for c in chunks
        ],
    }
