import json
import re

from app.agents.returns_agent.schemas import ReturnAgentAnswer, ReturnQuery

ORDER_NUMBER_RE = re.compile(r"\b(ORD-\d{4}-[A-Z0-9]+)\b", re.IGNORECASE)
EMAIL_RE = re.compile(r"[\w\.-]+@[\w\.-]+\.\w+")

RETURN_TRIGGERS = (
    "return", "return policy", "refund policy", "refund window",
    "replacement", "replace", "exchange", "damaged item", "defective",
    "eligible for return", "how many days to return",
)


def mock_is_return_query(text_lower: str) -> bool:
    """Return True if message asks about product returns, replacements, or return policy."""
    if any(w in text_lower for w in ("invoice", "charged twice", "double charge", "billing dispute")):
        return False
    return any(trigger in text_lower for trigger in RETURN_TRIGGERS)


def _extract_reason(text: str) -> str | None:
    match = re.search(r"(?:because|reason\s*:?|due to|item is|it is)\s+(.+)$", text, re.IGNORECASE)
    if match:
        return match.group(1).strip(" .")
    for hint in ("damaged", "defective", "wrong size", "doesn't fit", "not as described"):
        if hint in text.lower():
            return hint
    return None


def mock_parse_return_query(prompt: str) -> ReturnQuery:
    """Offline heuristic parser used by MockLLMProvider for ReturnQuery."""
    user_query = prompt.split("USER_QUERY:")[-1].strip() if "USER_QUERY:" in prompt else prompt
    q_low = user_query.lower()

    order_match = ORDER_NUMBER_RE.search(user_query)
    order_number = order_match.group(1).upper() if order_match else None

    email_match = EMAIL_RE.search(user_query)
    customer_email = email_match.group(0) if email_match else None

    resolution_type = "replacement" if any(w in q_low for w in ("replace", "replacement", "exchange")) else "refund"

    if any(w in q_low for w in ("eligible", "eligibility", "can i return", "check return")):
        intent = "check_eligibility"
    elif order_number and any(w in q_low for w in ("return", "refund", "replace", "replacement", "exchange", "create", "start", "initiate", "request")):
        intent = "create_return"
    elif "policy" in q_low or "how long" in q_low or "window" in q_low or "days" in q_low:
        intent = "policy_question"
    elif order_number:
        intent = "check_eligibility"
    else:
        intent = "create_return"

    confirmed = any(w in q_low for w in ("confirm", "yes", "proceed", "go ahead"))
    reason = _extract_reason(user_query)

    needs_clarification = intent in ("check_eligibility", "create_return") and not order_number
    return ReturnQuery(
        intent=intent,
        order_number=order_number,
        customer_email=customer_email,
        reason=reason,
        resolution_type=resolution_type,
        confirmed=confirmed,
        needs_clarification=needs_clarification,
        clarifying_question=(
            "Which order number would you like to return or check eligibility for (e.g., ORD-2026-1002)?"
            if needs_clarification
            else None
        ),
    )


def mock_compose_return_answer(prompt: str) -> ReturnAgentAnswer:
    """Offline reply synthesizer used by MockLLMProvider for ReturnAgentAnswer."""
    status_match = re.search(r"ELIGIBILITY_STATUS:\s*([a-z_]+)", prompt, re.IGNORECASE)
    status = status_match.group(1).lower() if status_match else "policy_answered"

    order = None
    if "ORDER_DATA:" in prompt:
        raw_order = prompt.split("ORDER_DATA:")[-1].split("RETURN_RECORD:")[0].strip()
        try:
            order = json.loads(raw_order) if raw_order and raw_order != "null" else None
        except Exception:
            order = None

    ret = None
    if "RETURN_RECORD:" in prompt:
        raw_ret = prompt.split("RETURN_RECORD:")[-1].split("POLICY_AND_DETAILS:")[0].strip()
        try:
            ret = json.loads(raw_ret) if raw_ret and raw_ret != "null" else None
        except Exception:
            ret = None

    policy = {}
    if "POLICY_AND_DETAILS:" in prompt:
        raw_pol = prompt.split("POLICY_AND_DETAILS:")[-1].strip()
        try:
            policy = json.loads(raw_pol)
        except Exception:
            policy = {}

    if status == "not_found":
        return ReturnAgentAnswer(
            summary_reply="I could not locate that order number. Please check your order ID (e.g., ORD-2026-1002) and try again.",
            follow_up_suggestions=["Check return policy", "Track ORD-2026-1002"],
        )

    if status == "return_created" and order and ret:
        return ReturnAgentAnswer(
            summary_reply=(
                f"Your {ret['resolution_type']} request for order {order['order_number']} is confirmed! "
                f"Refund estimate: ${ret['refund_amount']:.2f} (reason: '{ret['reason']}'). "
                "Free pickup is scheduled within 48 hours, with refund processed in 3-5 business days after pickup."
            ),
            follow_up_suggestions=[f"Track return status on {order['order_number']}"],
        )

    if status == "eligible" and order:
        days_left = policy.get("days_remaining", 0)
        window = policy.get("window_days", 30)
        return ReturnAgentAnswer(
            summary_reply=(
                f"Yes! Order {order['order_number']} (${order['total_amount']:.2f}) is delivered and eligible for "
                f"return or replacement ({days_left} day(s) remaining in its {window}-day return window)."
            ),
            follow_up_suggestions=[f"Request refund for {order['order_number']}", f"Request replacement for {order['order_number']}"],
        )

    if status in ("ineligible", "already_requested") and order:
        return ReturnAgentAnswer(
            summary_reply=policy.get("reason") or f"Order {order['order_number']} is currently not eligible for a new return.",
            follow_up_suggestions=["Read full return policy"],
        )

    if status == "aborted" and order:
        return ReturnAgentAnswer(
            summary_reply=f"Return submission cancelled — no return request was filed for {order['order_number']}.",
            follow_up_suggestions=[f"Check return eligibility for {order['order_number']}"],
        )

    return ReturnAgentAnswer(
        summary_reply=(
            f"ShopSphere Return Policy: {policy.get('standard_window_days', '14-30 days')}. "
            f"{policy.get('pickup_sla', 'Free pickup within 48 hours')}. "
            f"{policy.get('refund_timeline', 'Refunds processed within 3-5 business days after pickup')}."
        ),
        follow_up_suggestions=["Check return eligibility for ORD-2026-1002"],
    )
