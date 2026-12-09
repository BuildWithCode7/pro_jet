import json
import re

from app.agents.search_agent.search_schemas import ProductSearchQuery, SearchAgentAnswer


PRODUCT_TYPE_MAP = [
    ("blood pressure", "blood pressure monitor"),
    ("bp monitor", "blood pressure monitor"),
    ("thermometer", "thermometer"),
    ("oximeter", "oximeter"),
    ("first aid", "first aid"),
    ("whey", "whey protein"),
    ("protein", "whey protein"),
    ("creatine", "creatine"),
    ("pre-workout", "pre-workout"),
    ("preworkout", "pre-workout"),
    ("omega", "omega-3"),
    ("multivitamin", "multivitamin"),
    ("hoodie", "hoodie"),
    ("oxford", "oxford shirt"),
    ("shirt", "shirt"),
    ("t-shirt", "t-shirt"),
    ("tee", "t-shirt"),
    ("jeans", "jeans"),
    ("denim", "jeans"),
    ("jacket", "jacket"),
    ("puffer", "jacket"),
    ("sneakers", "sneakers"),
    ("shoes", "sneakers"),
    ("backpack", "backpack"),
    ("headphones", "headphones"),
    ("earbuds", "earbuds"),
    ("monitor", "monitor"),
    ("keyboard", "keyboard"),
    ("phone", "phone"),
    ("smartphone", "phone"),
    ("laptop", "laptop"),
    ("watch", "smartwatch"),
    ("espresso", "espresso"),
    ("purifier", "purifier"),
]

COLORS = (
    "burgundy", "midnight navy", "sky blue", "alpine olive", "forest olive",
    "sandstone", "charcoal", "indigo", "crimson", "emerald", "navy",
    "black", "white", "olive", "cobalt", "sage", "blush", "rose",
    "vanilla", "chocolate", "mocha", "copper", "mint", "gold",
    "blue raspberry", "berry", "sapphire", "titanium",
)

BRANDS = (
    "sonicpulse", "luminavision", "keycraft", "novatech", "urbanweave",
    "striderun", "nomadpack", "baristacraft", "pureair", "medcare",
    "oxipulse", "safeguard", "purewhey", "musclelab", "vitalcore",
    "threadcraft", "denimforge",
)

STOP_WORDS = {
    "have", "need", "want", "find", "search", "available", "availability",
    "stock", "size", "color", "under", "price", "with", "check",
    "looking", "please", "you", "any", "for", "the", "are",
}

SEARCH_TRIGGERS = (
    "search", "find", "looking for", "do you have", "is there", "available",
    "in stock", "stock", "hoodie", "shirt", "jeans", "jacket", "sneakers",
    "whey", "protein", "creatine", "pre-workout", "omega", "oximeter",
    "thermometer", "blood pressure", "bp monitor", "first aid", "headphones",
    "laptop", "phone", "monitor", "keyboard", "espresso", "purifier",
    "size ", "color ", "under $",
)

APPAREL_SIZES = ("xxxl", "3xl", "4xl", "xxl", "2xl", "xl", "xs")


def mock_is_product_search(message_lower: str) -> bool:
    """Return True when a chat message looks like a product availability lookup."""
    return any(trigger in message_lower for trigger in SEARCH_TRIGGERS)


def _find_first_keyword(text_lower: str, choices: tuple[str, ...]) -> str | None:
    for choice in choices:
        if choice in text_lower:
            return choice
    return None


def _format_size(raw: str) -> str:
    """Keep short garment/shoe codes uppercase (e.g. 'l' -> 'L', 'us 9' -> 'US 9')."""
    token = raw.strip()
    if len(token) <= 4 or token.lower().startswith("us"):
        return token.upper()
    return token


def _extract_size(text_lower: str) -> str | None:
    """Extract garment size, waist width, shoe size, or weight/capacity cleanly."""
    # Check phrases starting with the word "size" (e.g., "size L", "size XXXL", "size 10")
    explicit = re.search(
        r"\bsize\s+(xxxl|3xl|4xl|xxl|2xl|xl|xs|s|m|l|small|medium|large|us\s*\d{1,2}|\d{2}w|\d{1,3}(?:\s*(?:kg|g|gb|tb|inch|ml|l))?|one size)\b",
        text_lower,
    )
    if explicit:
        return _format_size(explicit.group(1))

    # Check standalone unambiguous sizes (avoids mistaking 'l' inside words)
    standalone = re.search(
        r"\b(xxxl|3xl|4xl|xxl|2xl|xl|xs|us\s*\d{1,2}|\d{2}w|\d+(?:\.\d+)?\s*(?:kg|g|gb|tb|inch|l))\b",
        text_lower,
    )
    if standalone:
        val = standalone.group(1).strip()
        return val.upper() if (val in APPAREL_SIZES or val.startswith("us")) else val

    return None


def _extract_max_price(text_lower: str) -> float | None:
    match = re.search(r"(?:under|below|less than|<=|max)\s*\$?\s*(\d+(?:\.\d+)?)", text_lower)
    return float(match.group(1)) if match else None


def mock_parse_search_query(prompt: str) -> ProductSearchQuery:
    """Offline heuristic parser used by MockLLMProvider for ProductSearchQuery."""
    user_query = prompt.split("USER_QUERY:")[-1].strip() if "USER_QUERY:" in prompt else prompt
    q_low = user_query.lower()

    product_type = next((mapped for kw, mapped in PRODUCT_TYPE_MAP if kw in q_low), None)
    color = _find_first_keyword(q_low, COLORS)
    brand = _find_first_keyword(q_low, BRANDS)
    size = _extract_size(q_low)
    max_price = _extract_max_price(q_low)
    keywords = [w for w in re.findall(r"[a-z0-9\-]{3,}", q_low) if w not in STOP_WORDS][:6]

    needs_clarification = product_type is None and brand is None and not keywords
    return ProductSearchQuery(
        product_type=product_type,
        brand=brand,
        color=color,
        size=size,
        keywords=keywords,
        max_price=max_price,
        needs_clarification=needs_clarification,
        clarifying_question=(
            "Could you tell me the item type, size, or color you'd like me to check in stock?"
            if needs_clarification
            else None
        ),
    )


def mock_compose_search_answer(prompt: str) -> SearchAgentAnswer:
    """Offline answer synthesizer used by MockLLMProvider for SearchAgentAnswer."""
    raw_json = prompt.split("LIVE_INVENTORY_MATCHES:")[-1].strip() if "LIVE_INVENTORY_MATCHES:" in prompt else "[]"
    try:
        items = json.loads(raw_json)
    except Exception:
        items = []

    if not items:
        return SearchAgentAnswer(
            summary_reply=(
                "I searched our 60-product live catalog and could not find a matching item with those details. "
                "Try broadening the color, size, or product type."
            ),
            availability_verdict="not_found",
            follow_up_suggestions=["Search hoodies", "Search whey protein", "Search blood pressure monitor"],
        )

    exact = [i for i in items if i.get("availability_status") == "available"]
    partial = [i for i in items if i.get("availability_status") == "partial_match"]
    top = exact[0] if exact else (partial[0] if partial else items[0])
    opts_text = "; ".join(
        f"{v.get('name')}: {', '.join(v.get('options', []))}"
        for v in (top.get("variants") or [])
    )

    if exact:
        reply = (
            f"Yes, available! {top['title']} (SKU: {top['sku']}) is in stock with "
            f"{top['stock_qty']} units ready to ship at ${top['price']:.2f} "
            f"(MRP ${top['mrp']:.2f}, {top['discount_percent']}% off). "
            f"{('Options: ' + opts_text + '. ') if opts_text else ''}"
            f"Delivers in {top['delivery_days']} day(s) with {top['return_window_days']}-day returns."
        )
        verdict = "available"
    elif partial:
        missing = ", ".join(top.get("missing_attributes") or [])
        reply = (
            f"We have a close in-stock match: {top['title']} (SKU: {top['sku']}) with "
            f"{top['stock_qty']} units at ${top['price']:.2f}, though it differs on ({missing}). "
            f"{('Available options: ' + opts_text + '.') if opts_text else ''}"
        )
        verdict = "partial_match"
    else:
        reply = f"{top['title']} (SKU: {top['sku']}) is currently out of stock (0 units)."
        verdict = "out_of_stock"

    return SearchAgentAnswer(
        summary_reply=reply,
        availability_verdict=verdict,
        follow_up_suggestions=[f"Check details for {top['sku']}"],
    )
