"""Indian storefront budgets. Catalog amounts remain in USD for existing clients."""
import re
from decimal import Decimal

from app.agents.search_agent.search_schemas import ProductSearchQuery

RATE = Decimal(80)
AMOUNT = r"(?:₹|\$|rs\.?|inr|usd)?\s*\d[\d,]*(?:\.\d+)?(?:\s*k\b)?(?![\w,]|\s*(?:kg|gb|ml|grams?|inch|g)\b)"
BUDGET = re.compile(
    rf"(?P<cue>\b(?:under|below|within|up to|upto|less than|at most|max(?:imum)?|"
    rf"budget(?:\s+(?:of|is))?|(?:at\s+)?(?:price|ptice|prcie|prize|pric)(?:\s+(?:of|is))?|"
    rf"priced at|make it|change (?:the )?budget to|around|above|over|at least|"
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


def normalize(text):
    text = " ".join(text.lower().strip(" \t\n?!.").split())
    text = re.sub(r"^(?:can|could) (?:u|you) (?:please )?", "", text)
    text = re.sub(r"\b(?:kaala|kala|kali)\b", "black", text)
    text = re.sub(r"\b(?:neela|nila|neeli)\b", "blue", text)
    text = re.sub(r"^(?:mujhe|mere liye) ", "", text)
    text = re.sub(r" (?:dikhao|dikha do|chahiye|dikhana)$", "", text)
    text = re.sub(r"\b(\d[\d,]*k?) (?:rupaye |rupees |rs )?(?:ke andar|se kam|tak)\b", r"under \1", text)
    text = re.sub(r"\b(?:of |in )?(\d{2}w?|xxl|xl|[sml]) (?:ki )?size\b", r"size \1", text)
    return text


def bounds(text):
    text = normalize(text)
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
    r"(?:(?P<color>blue|black|white|red|grey|gray|green|pink|navy|brown|purple|yellow|maroon|teal|cream|terracotta|walnut|mustard) )?"
    r"(?P<item>shirts?|t-shirts?|hoodies?|jeans|pants?|trousers|jackets?|shoes|sneakers|"
    r"bags?|backpacks?|headphones|earbuds|smartwatches|smartwatch|phones?|mobiles?|"
    r"laptops?|keyboards?|monitors?|whey protein|protein powder|creatine|pre-workout|"
    r"kurtas?|kurtis?|sarees?|leggings|dupattas?|dresses|dress|skirts?|joggers?|shorts|vests?|"
    r"cargo pants|track pants|palazzos?|pyjamas?|sweatshirts?|cardigans?|polo t-shirts?|"
    r"sofas?|couch|chairs?|armchairs?|beds?|wardrobes?|tables?|study tables?|dining tables?|"
    r"coffee tables?|side tables?|desks?|bookshelves|bookshelf|stools?|shoe racks?|tv units?|"
    r"furniture|home decor|home decorations?|lamps?|mirrors?|clocks?|rugs?|curtains?|wall art|"
    r"cushions?|vases?|planters?|baskets?|photo frames?|candles?|door mats?|trays?)"
    r"(?: (?:in )?size (?P<size>xxl|xl|[sml]|\d{2}w?))?", re.I)


def catalog_request(text):
    body = normalize(text)
    body = CATALOG_REQUEST.sub("", body, count=1)
    budget = BUDGET.search(body)
    if budget and budget.end() == len(body):
        body = body[:budget.start()].strip()
    match = ITEM.fullmatch(body)
    if not match:
        return None
    item = match["item"]
    if item in {"home decor", "home decoration", "home decorations", "furniture"}:
        return ProductSearchQuery(category="Furniture" if item == "furniture" else "Home Decor",
                                  color=match["color"], cheapest=bool(match["cheap"]))
    if item == "bookshelves":
        item = "bookshelf"
    elif item == "dresses":
        item = "dress"
    elif item == "smartwatches":
        item = "smartwatch"
    elif item not in {"jeans", "pants", "trousers", "shoes", "sneakers", "headphones", "earbuds", "dress", "leggings", "shorts", "cargo pants", "track pants"}:
        item = item.removesuffix("s")
    if item == "pant":
        item = "pants"
    return ProductSearchQuery(product_type=item, color=match["color"],
                              size=match["size"].upper() if match["size"] else None,
                              cheapest=bool(match["cheap"]))


COLOR = r"black|blue|navy|green|grey|gray|white|red|brown|pink|purple|yellow|charcoal|indigo|burgundy|olive|beige|orange|sage"
SIZE = r"xxxl|xxl|xl|xs|[sml]|\d{1,2}w?"


def refinement(text, previous):
    """Only consume a whole filter update. Never route mixed support commands as edits."""
    if not previous or not (previous.get("product_type") or previous.get("category")):
        return None
    old = ProductSearchQuery.model_validate(previous)
    body = normalize(text)
    if body in {"any size", "all sizes"}:
        old.size = None
        return old
    if body in {"any price", "no budget", "remove budget"}:
        old.min_price = old.max_price = None
        return old
    if CHEAPEST.fullmatch(body):
        if body == "show the cheapest options":
            old.min_price = old.max_price = None
        old.cheapest = True
        return old
    if ANY.fullmatch(body):
        return old
    limits = bounds(body)
    if limits:
        match = BUDGET.search(body)
        body = (body[:match.start()] + " " + body[match.end():]).strip() if match else ""
        old.min_price, old.max_price = limits
    body = re.sub(r"^(?:show(?: me)?|change (?:it|the colou?r) to|in|only|try) ", "", body)
    body = re.sub(r" (?:instead|please|ones?|only)$", "", body)
    body = re.sub(r"\b(?:and|in|of)\b", " ", body).strip(" ,")
    size = re.search(rf"\b(?:size|waist) (?:to )?({SIZE})\b", body)
    if size:
        old.size = size[1].upper()
        body = (body[:size.start()] + body[size.end():]).strip(" ,")
    color = re.fullmatch(rf"(?:colou?r )?({COLOR}|any)(?: colou?r)?", body)
    if color or size:
        # Older model-parsed searches can contain redundant colour and size keywords.
        old.keywords = []
    if color:
        old.color = None if color[1] == "any" else color[1]
    elif body or not (size or limits):
        return None
    return old


def direct_query(text, previous=None):
    text = normalize(text)
    limits = bounds(text)
    query = refinement(text, previous)
    if query:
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
        if previous and query.product_type == previous.get("product_type"):
            query.color = query.color or previous.get("color")
            query.size = query.size or previous.get("size")
            query.min_price, query.max_price = previous.get("min_price"), previous.get("max_price")
    if limits:
        query.min_price, query.max_price = limits
    return query


def describe(query, matches, lowest=None, message=""):
    label = query.product_type or query.category or "products"
    if label == "Workout Supplements":
        label = "gym supplements"
    label = " ".join(part for part in [query.color, label, f"in size {query.size}" if query.size else None] if part)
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
        if price and (query.color or query.size):
            return (f"I couldn’t find any {label}{price}. Would you like to try another colour or size?", [])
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
        if all(m["availability_status"] == "partial_match" for m in matches):
            reply = f"No exact match for {label}{price}. Closest alternative:\n" + "\n".join(lines)
            return reply + "\n\nWould you like to try another colour or size?", []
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
