import re

from app.agents.order_agent.schemas import OrderAgentAnswer, OrderQuery

REFERENCE = r"ORD-\d{4}-[A-Z0-9]+"
ASK_NUMBER = "Which order would you like to cancel? Send its order number from My Orders."


def order_followup(message: str, reference: str) -> str:
    """Resolve explicit references only. Never synthesize a confirmation."""
    text = message.lower().strip(" !?.")
    if not re.fullmatch(REFERENCE, reference):
        return message
    if text in {"track it", "where is it", "track that order", "what is its status"}:
        return f"track {reference}"
    if text in {"cancel it", "cancel that order", "cancel this order"}:
        return f"cancel {reference}"
    if text in {"can i return it", "is it returnable", "can i return this order"}:
        return f"Is order {reference} eligible for return?"
    return message


def order_command(message: str) -> OrderQuery | None:
    text = message.strip().rstrip(".!?").strip()
    tracking = re.fullmatch(rf"(?:(?:track|check|status of)(?: my)?(?: order)?\s+)?#?({REFERENCE})", text, re.I)
    if tracking:
        return OrderQuery(intent="track", order_number=tracking[1].upper())
    cancel = re.fullmatch(
        rf"(?:(?:i want to|i need to|please|can you|confirm)\s+)?cancel(?: my| the)?"
        rf"(?: order)?(?:\s+#?({REFERENCE}))?(?: because (.+))?", text, re.I)
    if not cancel or not (cancel[1] or "order" in text.lower()):
        return None
    number = cancel[1].upper() if cancel[1] else None
    return OrderQuery(intent="cancel", order_number=number, cancel_reason=cancel[2],
                      confirmed=bool(number and text.lower() == f"confirm cancel {number.lower()}"),
                      needs_clarification=not number,
                      clarifying_question=None if number else ASK_NUMBER)


def format_order_answer(action, order, orders):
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
