import json
import re

from app.agents.order_agent.schemas import OrderAgentAnswer, OrderQuery

ORDER_NUMBER_RE = re.compile(r"\b(ORD-\d{4}-[A-Z0-9]+)\b", re.IGNORECASE)
EMAIL_RE = re.compile(r"[\w\.-]+@[\w\.-]+\.\w+")

ORDER_TRIGGERS = (
    "track", "where is my order", "where's my order", "order status",
    "delivery status", "shipment", "carrier", "tracking",
    "cancel order", "cancel my order", "cancel ord-", "my orders", "list orders",
)


def mock_is_order_query(text_lower: str) -> bool:
    """Return True if message asks about tracking, listing, or cancelling an order."""
    if any(w in text_lower for w in ("return", "replace", "exchange", "damaged", "defective")):
        return False
    if ORDER_NUMBER_RE.search(text_lower) and "refund" not in text_lower:
        return True
    return any(trigger in text_lower for trigger in ORDER_TRIGGERS)


def _extract_cancel_reason(text: str) -> str | None:
    match = re.search(r"(?:because|reason\s*:?|due to)\s+(.+)$", text, re.IGNORECASE)
    if match:
        return match.group(1).strip(" .")
    return None


def mock_parse_order_query(prompt: str) -> OrderQuery:
    """Offline heuristic parser used by MockLLMProvider for OrderQuery."""
    user_query = prompt.split("USER_QUERY:")[-1].strip() if "USER_QUERY:" in prompt else prompt
    q_low = user_query.lower()

    order_match = ORDER_NUMBER_RE.search(user_query)
    order_number = order_match.group(1).upper() if order_match else None

    email_match = EMAIL_RE.search(user_query)
    customer_email = email_match.group(0) if email_match else None

    if "cancel" in q_low:
        intent = "cancel"
    elif any(w in q_low for w in ("my orders", "list orders", "all orders", "recent orders")):
        intent = "list"
    else:
        intent = "track"

    confirmed = any(w in q_low for w in ("confirm", "yes", "proceed", "go ahead"))
    cancel_reason = _extract_cancel_reason(user_query)

    needs_clarification = intent in ("track", "cancel") and not order_number and not customer_email
    return OrderQuery(
        intent=intent,
        order_number=order_number,
        customer_email=customer_email,
        cancel_reason=cancel_reason,
        confirmed=confirmed,
        needs_clarification=needs_clarification,
        clarifying_question=(
            "Please share your order number (for example, ORD-2026-1003) or account email so I can check your order."
            if needs_clarification
            else None
        ),
    )


def mock_compose_order_answer(prompt: str) -> OrderAgentAnswer:
    """Offline reply synthesizer used by MockLLMProvider for OrderAgentAnswer."""
    action_match = re.search(r"ACTION_TAKEN:\s*([a-z_]+)", prompt, re.IGNORECASE)
    action = action_match.group(1).lower() if action_match else "tracked"

    raw_order = "{}"
    if "ORDER_DATA:" in prompt:
        raw_order = prompt.split("ORDER_DATA:")[-1].split("ORDERS_LIST:")[0].strip()
    raw_list = prompt.split("ORDERS_LIST:")[-1].strip() if "ORDERS_LIST:" in prompt else "[]"

    try:
        order = json.loads(raw_order) if raw_order and raw_order != "null" else None
    except Exception:
        order = None
    try:
        orders = json.loads(raw_list)
    except Exception:
        orders = []

    if action == "not_found":
        return OrderAgentAnswer(
            summary_reply="I could not find that order in ShopSphere. Please double-check the order number (e.g., ORD-2026-1003).",
            follow_up_suggestions=["List recent orders", "Check ORD-2026-1003"],
        )

    if action == "listed":
        if not orders:
            return OrderAgentAnswer(
                summary_reply="No orders were found matching your query.",
                follow_up_suggestions=["Browse products"],
            )
        summary = "; ".join(f"{o['order_number']} ({o['status']}, ${o['total_amount']:.2f})" for o in orders[:4])
        return OrderAgentAnswer(
            summary_reply=f"Here are your recent ShopSphere orders: {summary}.",
            follow_up_suggestions=[f"Track {orders[0]['order_number']}"],
        )

    if not order:
        return OrderAgentAnswer(
            summary_reply="Unable to load order details right now.",
            follow_up_suggestions=["List recent orders"],
        )

    if action == "cancelled":
        return OrderAgentAnswer(
            summary_reply=(
                f"Order {order['order_number']} (${order['total_amount']:.2f}) is now cancelled. "
                f"Inventory stock was restored and payment status is '{order['payment_status']}'."
            ),
            follow_up_suggestions=[f"Check status of {order['order_number']}"],
        )

    if action == "blocked":
        return OrderAgentAnswer(
            summary_reply=(
                f"Order {order['order_number']} cannot be cancelled because its status is '{order['status']}'. "
                "If it has already been delivered, use our Returns & Refund Policy Agent instead."
            ),
            follow_up_suggestions=[f"Check return eligibility for {order['order_number']}"],
        )

    if action == "aborted":
        return OrderAgentAnswer(
            summary_reply=f"Cancellation cancelled — order {order['order_number']} stays '{order['status']}'.",
            follow_up_suggestions=[f"Track {order['order_number']}"],
        )

    latest = order.get("latest_event") or {}
    step_info = f" Latest update: {latest.get('title')} at {latest.get('location')}." if latest else ""
    reply = (
        f"Order {order['order_number']} is currently '{order['status']}' "
        f"(Total: ${order['total_amount']:.2f}, Carrier: {order['carrier']}, "
        f"Tracking: {order['tracking_number']}, ETA: {order['estimated_delivery']}).{step_info}"
    )
    return OrderAgentAnswer(
        summary_reply=reply,
        follow_up_suggestions=[
            f"Cancel {order['order_number']}" if order.get("can_cancel") else f"Return {order['order_number']}"
        ],
    )
