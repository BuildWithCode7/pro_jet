import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.order_agent.order_service import find_order, serialize_order
from app.config import get_settings
from app.services.returns import evaluate_return_eligibility, serialize_return_request, request_return
from app.tools.retrieval import search_knowledge_base


DEFAULT_RETURN_POLICY = {
    "standard_window_days": "14-30 days depending on product category (see item return window)",
    "pickup_sla": "Free doorstep pickup scheduled within 48 hours of return approval",
    "refund_timeline": "Refund processed to original payment method within 3-5 business days after pickup verification",
    "replacement_option": "Instant free replacement available for damaged, defective, or wrong-size deliveries",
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
    ret = await request_return(db, order, reason, res_type, "Created by ShopSphere Returns & Refund Policy Agent")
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
