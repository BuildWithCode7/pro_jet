"""Indian storefront budgets. Catalog amounts remain in USD for existing clients."""
import re
from decimal import Decimal

from app.agents.search_agent.search_schemas import ProductSearchQuery

RATE = Decimal(80)
AMOUNT = r"(?:₹|\$|rs\.?|inr|usd)?\s*\d[\d,]*(?:\.\d+)?(?:\s*k\b)?(?![\w,]|\s*(?:kg|gb|ml|grams?|inch|g)\b)"
BUDGET = re.compile(
    rf"(?P<cue>\b(?:under|below|within|up to|upto|less than|at most|max(?:imum)?|"
    rf"budget(?: of| is)?|price(?: of| is)?|priced at|around|above|over|at least|"
    rf"more than|between|from|for|at)\s*[:=]?\s*|(?=[₹$]|\b(?:rs\.?|inr|usd)\s*\d))"
    rf"(?P<first>{AMOUNT})(?:\s*(?:-|–|and|to)\s*(?P<second>{AMOUNT}))?", re.I)
SUPPLEMENTS = re.compile(r"\b(?:gym|workout|fitness|sports?)\s+sup+l+[ei]ments?\b|\bsup+l+[ei]ments?\b", re.I)
SPECIFIC = re.compile(r"\b(?:whey|protein|creatine|pre.?workout|omega|multivitamins?|mass gainer|musclelab|purewhey|nitroboost|vitalcore)\b", re.I)
ANY = re.compile(r"(?:any(?:thing| one| type)?|all|no preference|whatever)[.!?]*", re.I)
CHEAPEST = re.compile(r"(?:show(?: me)? )?(?:the )?(?:cheapest|lowest[- ]priced?|most affordable)(?: available)?(?: options?| ones?)?[.!?]*", re.I)


def inr(usd):
    value = (Decimal(str(usd)) * RATE).quantize(Decimal("0.01"))
    whole, fraction = f"{value:.2f}".split(".")
    groups = [whole[-3:]]
    whole = whole[:-3]
    while whole:
        groups.insert(0, whole[-2:])
        whole = whole[:-2]
    return "₹" + ",".join(groups) + ("" if fraction == "00" else "." + fraction)


def amount(token, dollars=False):
    cleaned = token.lower().strip().replace(",", "")
    value = Decimal(re.search(r"\d+(?:\.\d+)?", cleaned)[0])
    if cleaned.endswith("k"):
        value *= 1000
    if not (cleaned.startswith(("$", "usd")) or (dollars and cleaned[0].isdigit())):
        value /= RATE
    return float(value)


def bounds(text):
    match = BUDGET.search(text)
    if not match:
        standalone = re.fullmatch(rf"({AMOUNT})(?:\s*(?:rupees|rs|inr))?[.!?]?", text.strip(), re.I)
        return (None, amount(standalone[1])) if standalone else None
    first = amount(match["first"])
    if match["second"]:
        second = amount(match["second"], match["first"].strip().lower().startswith(("$", "usd")))
        return tuple(sorted((first, second)))
    if match["cue"].strip().lower() in {"above", "over", "at least", "more than", "from"}:
        return first, None
    return None, first


GAIN = re.compile(
    r"\b(?:(?:gain|increase|put on|build)\s+(?:(?:my|body|some|more|healthy)\s+){0,3}weight"
    r"|weight[- ]gain|bulk up)\b", re.I)
EXCLUDE = re.compile(
    r"\b(?:lose|loss|avoid|prevent|stop|unwanted|unexpected|unintentional|sudden|rapid|"
    r"don.t|not|child|baby|pregnant|allerg\w*|doctor|symptom\w*|medicine|diabetes|kidney|"
    r"vegan|lactose|dairy.free|without|order|cancel|refund|return|exchange|pain|side effects?)\b", re.I)


# Only accept complete, unambiguous catalog requests. Unrecognized constraints
# must go through the semantic parser rather than being silently discarded.
CATALOG_REQUEST = re.compile(
    r"^(?:please )?(?:(?:show|find|get|suggest|recommend)(?: me)?|i (?:need|want)(?: to buy)?|"
    r"looking for|search for|do you have)\s+", re.I)
ITEM = re.compile(
    r"(?:(?:a|an|some|any|the) )?(?:(?P<cheap>cheapest) )?"
    r"(?:(?P<color>blue|black|white|red|grey|gray|green|pink|navy|brown|purple|yellow) )?"
    r"(?P<item>shirts?|t-shirts?|hoodies?|jeans|pants|trousers|jackets?|shoes|sneakers|"
    r"bags?|backpacks?|headphones|earbuds|smartwatches|smartwatch|phones?|mobiles?|"
    r"laptops?|keyboards?|monitors?|whey protein|protein powder|creatine|pre-workout)"
    r"(?: (?:in )?size (?P<size>xxl|xl|[sml]|\d{2}w))?", re.I)


def catalog_request(text):
    body = " ".join(text.lower().rstrip("?! .").split())
    body = CATALOG_REQUEST.sub("", body, count=1)
    budget = BUDGET.search(body)
    if budget and budget.end() == len(body):
        body = body[:budget.start()].strip()
    match = ITEM.fullmatch(body)
    if not match:
        return None
    item = match["item"]
    if item == "smartwatches":
        item = "smartwatch"
    elif item not in {"jeans", "pants", "trousers", "shoes", "sneakers", "headphones", "earbuds"}:
        item = item.removesuffix("s")
    return ProductSearchQuery(product_type=item, color=match["color"],
                              size=match["size"].upper() if match["size"] else None,
                              cheapest=bool(match["cheap"]))


def direct_query(text, previous=None):
    text = text.strip()
    limits = bounds(text)
    cue = BUDGET.fullmatch(text.rstrip("?! ."))
    if previous and (ANY.fullmatch(text) or CHEAPEST.fullmatch(text) or cue or
                     re.fullmatch(rf"{AMOUNT}(?:\s*rupees)?", text, re.I)):
        query = ProductSearchQuery.model_validate(previous)
        if CHEAPEST.fullmatch(text):
            query.min_price = query.max_price = None
            query.cheapest = True
        query.needs_clarification = False
        query.clarifying_question = None
    elif GAIN.search(text) and not EXCLUDE.search(text):
        query = ProductSearchQuery(category="Workout Supplements", product_type="whey protein",
                                   in_stock_only=True, cheapest=True)
    elif SUPPLEMENTS.search(text) and not SPECIFIC.search(text) and not re.search(
        r"\b(?:order|cancel|refund|return|exchange|damaged|payment|invoice|delivery status)\b", text, re.I
    ):
        query = ProductSearchQuery(category="Workout Supplements", in_stock_only=True)
    else:
        query = catalog_request(text)
        if query is None:
            return None
    if limits:
        query.min_price, query.max_price = limits
    return query


def describe(query, matches, lowest=None, message=""):
    label = query.product_type or query.category or "products"
    if label == "Workout Supplements":
        label = "gym supplements"
    low, high = query.min_price, query.max_price
    price = ""
    if low is not None and high is not None:
        price = f" between {inr(low)} and {inr(high)}"
    elif high is not None:
        price = f" within {inr(high)}"
    elif low is not None:
        price = f" from {inr(low)}"
    if not matches:
        if lowest is not None and high is not None and lowest > high:
            if ANY.fullmatch(message.strip()):
                return (f"Even with any type or brand, nothing fits {inr(high)}. "
                        f"The lowest price is {inr(lowest)}. You can give me a new budget "
                        "or say “show the cheapest options”.", ["Show the cheapest options"])
            return (f"I couldn’t find any {label}{price}. The lowest in-stock price is {inr(lowest)}. "
                    "Would you like to see the cheapest options?", ["Show the cheapest options"])
        if price:
            return (f"I couldn’t find any {label}{price}. Would you like to see the lowest-priced options instead?",
                    ["Show the cheapest options"])
        return f"I couldn’t find any {label}. Try a different brand or product type.", []
    lines = []
    for index, item in enumerate(matches, 1):
        status = item["availability_status"]
        note = ""
        if status == "out_of_stock":
            note = " · Out of stock"
        elif status == "partial_match":
            note = " · Close match: " + ", ".join(item["missing_attributes"])
        lines.append(f"{index}. {item['title']} — {inr(item['price'])}{note}")
    intro = "Lowest-priced options" if query.cheapest else "Here’s what I found"
    if query.product_type == "whey protein" and query.category == "Workout Supplements":
        intro = "Here are some in-stock whey protein options"
    reply = intro + price + ":\n" + "\n".join(lines)
    if not any(m["availability_status"] == "available" for m in matches):
        return reply + "\n\nWould you like to broaden your search?", []
    if GAIN.search(message) and not EXCLUDE.search(message):
        reply += ("\n\nFor gradual weight gain, try adding a snack between meals, such as a banana "
                  "with peanut butter, and include protein-rich foods like dal or paneer. "
                  "Protein powder is optional. These whey products contain milk.")
    if high is None:
        question = "What’s your maximum budget in rupees so I can narrow these down?"
    elif len(matches) > 1:
        question = "Would you like to lower the budget? Send a new amount in rupees."
    else:
        return reply, []
    return reply + "\n\n" + question, []
