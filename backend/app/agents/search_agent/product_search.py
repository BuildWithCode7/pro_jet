import re
import uuid
from typing import Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.search_agent.search_schemas import ProductSearchQuery
from app.models.ecommerce import Product
from app.services.ecommerce_seed import ensure_store_seeded


# Common size shortcuts mapped to equivalent labels used in product variants
SIZE_ALIASES: dict[str, list[str]] = {
    "s": ["s", "small"],
    "small": ["s", "small"],
    "m": ["m", "medium", "medium set"],
    "medium": ["m", "medium", "medium set"],
    "l": ["l", "large", "large set"],
    "large": ["l", "large", "large set"],
    "xl": ["xl", "x-large", "extra large", "xl set"],
    "xxl": ["xxl", "2xl"],
    "2xl": ["xxl", "2xl"],
}

# Customer search words expanded to related catalog terms
TYPE_SYNONYMS: dict[str, list[str]] = {
    "shirt": ["shirt", "oxford"],
    "tshirt": ["t-shirt", "tee", "activewear"],
    "t-shirt": ["t-shirt", "tee", "activewear"],
    "tee": ["t-shirt", "tee"],
    "jeans": ["jeans", "denim"],
    "pant": ["jeans", "denim"],
    "pants": ["jeans", "denim", "trousers"],
    "hoodie": ["hoodie", "sweatshirt", "fleece"],
    "jacket": ["jacket", "puffer", "outerwear"],
    "coat": ["jacket", "puffer"],
    "shoes": ["sneakers", "footwear", "shoes"],
    "sneaker": ["sneakers", "footwear"],
    "sneakers": ["sneakers", "footwear"],
    "bag": ["backpack", "bag"],
    "backpack": ["backpack"],
    "protein": ["protein", "whey", "isolate"],
    "whey": ["whey", "protein", "isolate"],
    "supplement": ["supplements", "whey", "creatine", "pre-workout", "multivitamin", "omega-3"],
    "supplements": ["supplements", "whey", "creatine", "pre-workout", "multivitamin", "omega-3"],
    "preworkout": ["pre-workout", "preworkout", "nitroboost"],
    "pre-workout": ["pre-workout", "nitroboost"],
    "vitamins": ["multivitamin", "omega-3", "vitamin"],
    "vitamin": ["multivitamin", "omega-3", "vitamin"],
    "medical": ["medical", "blood pressure", "thermometer", "oximeter", "first aid"],
    "bp": ["blood pressure", "bp"],
    "thermometer": ["thermometer", "temperature", "fever"],
    "oximeter": ["oximeter", "spo2", "oxygen"],
    "first aid": ["first aid", "trauma", "bandage"],
    "headphone": ["headphones", "anc", "audio"],
    "headphones": ["headphones", "anc"],
    "earbuds": ["earbuds", "tws"],
    "watch": ["smartwatch", "watch", "amoled"],
    "smartwatch": ["smartwatch", "watch"],
    "phone": ["smartphone", "phone", "5g"],
    "mobile": ["smartphone", "phone", "5g"],
    "laptop": ["laptop", "ultrabook"],
    "keyboard": ["keyboard", "mechanical"],
    "monitor": ["monitor", "oled", "4k"],
    "coffee": ["espresso", "coffee"],
    "espresso": ["espresso", "coffee"],
    "couch": ["sofa"],
    "sofa": ["sofa", "loveseat"],
    "desk": ["study table", "desks"],
    "bookshelf": ["bookshelves", "bookcase"],
    "bed": ["beds", "bed frame"],
    "trousers": ["pants", "jeans", "denim"],
    "purifier": ["purifier", "hepa"],
}


def _clean_words(text: str) -> str:
    """Turn punctuation separators into spaces so whole-word checks are simple."""
    text_without_symbols = re.sub(r"[/,()\-_:]+", " ", text.lower())
    return " ".join(text_without_symbols.split())


def _has_whole_word(needle: str, haystack: str) -> bool:
    """Return True if needle appears as a complete word/size (so 'L' does not match 'XL')."""
    target = _clean_words(needle)
    pool = _clean_words(haystack)
    if not target or not pool:
        return False

    # Direct space-padded word/phrase check
    if f" {target} " in f" {pool} ":
        return True

    # Handle waist / shoe numbers like "34" matching "34W" or "US 34"
    if target.isdigit():
        return bool(re.search(rf"\b(?:us\s*)?{re.escape(target)}w?\b", pool))

    # Handle weights / capacities like "2kg" vs "2 kg" or "500g" vs "500 g"
    unit_match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(kg|g|gb|tb|inch|ml|l)", target)
    if unit_match:
        num, unit = unit_match.groups()
        return bool(re.search(rf"\b{re.escape(num)}\s*{re.escape(unit)}\b", pool))

    return False


def _get_variant_options(product: Product) -> list[str]:
    """Flatten all variant option strings (sizes, colors, flavors) from a product."""
    options: list[str] = []
    for variant in product.variants or []:
        for opt in variant.get("options") or []:
            options.append(str(opt))
    return options


def _match_size(requested_size: str, product: Product) -> tuple[bool, str | None]:
    """Check whether a requested size/capacity exists in variants, title, or specs."""
    req = requested_size.strip().lower()
    candidates = SIZE_ALIASES.get(req, [req])

    # 1. Check explicit product variants first
    for option in _get_variant_options(product):
        for candidate in candidates:
            if _has_whole_word(candidate, option):
                return True, option

    # 2. Fallback to title, subcategory, and spec values (e.g. "2kg", "27-inch")
    specs_text = " ".join(f"{k} {v}" for k, v in (product.specs or {}).items())
    product_text = f"{product.title} {product.subcategory} {specs_text}"
    for candidate in candidates:
        if _has_whole_word(candidate, product_text):
            return True, requested_size

    return False, None


def _match_attribute(requested_value: str, product: Product) -> tuple[bool, str | None]:
    """Check if a color, flavor, or edition appears in variants, description, or specs."""
    req = requested_value.strip().lower()
    if not req:
        return False, None

    for option in _get_variant_options(product):
        if _has_whole_word(req, option) or req in option.lower():
            return True, option

    for text in (product.title, product.subcategory, product.description):
        if _has_whole_word(req, text) or req in text.lower():
            return True, requested_value

    for spec_value in (product.specs or {}).values():
        text_val = str(spec_value)
        if _has_whole_word(req, text_val) or req in text_val.lower():
            return True, text_val

    return False, None


def _expand_terms(text: str) -> list[str]:
    """Expand a user phrase into catalog search keywords using TYPE_SYNONYMS."""
    cleaned = text.strip().lower()
    if not cleaned:
        return []

    raw_terms = [cleaned]
    if cleaned in TYPE_SYNONYMS:
        raw_terms.extend(TYPE_SYNONYMS[cleaned])
    else:
        for word in re.findall(r"[a-z0-9\-]+", cleaned):
            if word in TYPE_SYNONYMS:
                raw_terms.extend(TYPE_SYNONYMS[word])
            elif len(word) >= 3:
                singular = word[:-1] if len(word) > 4 and word.endswith("s") else word
                raw_terms.append(singular)

    # Deduplicate while preserving order
    return list(dict.fromkeys(raw_terms))


def _build_searchable_text(product: Product) -> str:
    """Combine all product text fields into one lowercase string for fast matching."""
    highlights = " ".join(product.highlights or [])
    specs = " ".join(f"{k} {v}" for k, v in (product.specs or {}).items())
    variants = " ".join(_get_variant_options(product))
    return " ".join([
        product.title,
        product.brand,
        product.category,
        product.subcategory,
        product.description,
        highlights,
        specs,
        variants,
    ]).lower()


def _build_availability_summary(product: Product, missing_attrs: list[str]) -> tuple[str, str]:
    """Determine final availability status and human-readable explanation for one item."""
    if product.stock_qty <= 0:
        return "out_of_stock", "Matched catalog item, but currently out of stock (0 units)."

    if missing_attrs:
        diff_text = ", ".join(missing_attrs)
        return "partial_match", f"In stock ({product.stock_qty} units), but differs on: {diff_text}."

    if product.stock_qty > 15:
        return "available", f"In stock ({product.stock_qty} units available) matching all requested details."

    return "available", f"Low stock: only {product.stock_qty} units left — available for immediate dispatch."


def _format_match_item(
    product: Product,
    avail_status: str,
    avail_reason: str,
    matched_attrs: list[str],
    missing_attrs: list[str],
) -> dict[str, Any]:
    """Serialize a Product ORM record into a clean API-ready match dictionary."""
    return {
        "id": str(product.id),
        "slug": product.slug,
        "sku": product.sku,
        "title": product.title,
        "brand": product.brand,
        "category": product.category,
        "subcategory": product.subcategory,
        "price": float(product.price),
        "mrp": float(product.mrp),
        "discount_percent": int(product.discount_percent),
        "rating": float(product.rating),
        "review_count": int(product.review_count),
        "stock_qty": int(product.stock_qty),
        "image_url": product.image_url,
        "variants": product.variants or [],
        "specs": product.specs or {},
        "warranty_months": int(product.warranty_months),
        "return_window_days": int(product.return_window_days),
        "delivery_days": int(product.delivery_days),
        "cash_on_delivery": bool(product.cash_on_delivery),
        "availability_status": avail_status,
        "availability_reason": avail_reason,
        "matched_attributes": matched_attrs,
        "missing_attributes": missing_attrs,
    }


def _evaluate_product(
    product: Product,
    query: ProductSearchQuery,
    type_terms: list[str],
    extra_keywords: list[str],
) -> tuple[int, dict[str, Any]] | None:
    """
    Score one catalog product against requested attributes.
    Returns (score, match_dict) or None if the product does not match core terms.
    """
    if (query.category == "Workout Supplements" and query.product_type == "whey protein"
            and ("whey" not in product.title.lower() or "stack" in product.title.lower()
                 or "starter pack" in product.title.lower())):
        return None
    if query.in_stock_only and product.stock_qty <= 0:
        return None

    searchable = _build_searchable_text(product)
    title_low = product.title.lower()
    subcat_low = product.subcategory.lower()

    score = 0
    matched: list[str] = []
    missing: list[str] = []

    # 1. Category check
    if query.category:
        cat_req = query.category.lower()
        cat_prod = product.category.lower()
        if cat_req in cat_prod or cat_prod in cat_req:
            score += 18
            matched.append(f"Category: {product.category}")
        elif not query.product_type or query.category == "Workout Supplements":
            return None

    # 2. Brand check
    brand_hit = bool(query.brand and (query.brand.lower() in product.brand.lower() or query.brand.lower() in title_low))
    if query.brand:
        if brand_hit:
            score += 30
            matched.append(f"Brand: {product.brand}")
        else:
            missing.append(f"Brand '{query.brand}'")

    # 3. Core product type check
    type_hit = False
    for term in type_terms:
        if term == "bed" and "bed" not in title_low.split():
            continue
        if term == "shirt" and "t-shirt" in title_low:
            continue
        # ANC is a feature acronym, not the substring in "performance".
        if term == "anc" and not _has_whole_word(term, searchable):
            continue
        if term in subcat_low or term in title_low:
            score += 40
            type_hit = True
        elif term in searchable:
            score += 20
            type_hit = True
    if type_terms and type_hit:
        matched.append(f"Type: {product.subcategory}")

    # 4. General keywords check
    kw_hits = 0
    for kw in extra_keywords:
        if kw in title_low:
            score += 14
            kw_hits += 1
        elif kw in searchable:
            score += 7
            kw_hits += 1

    # Skip completely unrelated products when the user asked for a specific item or keyword
    if (type_terms or extra_keywords) and not type_hit and kw_hits == 0 and not brand_hit:
        return None

    # 5. Optional filters: color, size, flavor/edition, price limits
    if query.color:
        ok, found = _match_attribute(query.color, product)
        score += 28 if ok else 0
        (matched if ok else missing).append(f"Color/Finish: {found}" if ok else f"Color '{query.color}'")

    if query.size:
        ok, found = _match_size(query.size, product)
        score += 28 if ok else 0
        (matched if ok else missing).append(f"Size/Spec: {found}" if ok else f"Size '{query.size}'")

    if query.flavor_or_edition:
        ok, found = _match_attribute(query.flavor_or_edition, product)
        score += 22 if ok else 0
        (matched if ok else missing).append(f"Variant: {found}" if ok else f"Edition '{query.flavor_or_edition}'")

    # A price limit is mandatory, including for variant alternatives.
    if query.max_price is not None and product.price > query.max_price:
        return None
    if query.min_price is not None and product.price < query.min_price:
        return None

    # 6. Build status & rank exact in-stock items first
    avail_status, avail_reason = _build_availability_summary(product, missing)
    rank_bonus = {"available": 50, "partial_match": 15, "out_of_stock": 0}[avail_status]
    if product.is_bestseller:
        rank_bonus += 4

    item_dict = _format_match_item(product, avail_status, avail_reason, matched, missing)
    return (score + rank_bonus, item_dict)


async def search_store_inventory(
    db: AsyncSession,
    organization_id: str | uuid.UUID,
    query: ProductSearchQuery,
    limit: int = 8,
    chat_results: bool = False,
) -> dict[str, Any]:
    """Search live ShopSphere inventory and report stock and variant availability."""
    org_uuid = uuid.UUID(str(organization_id))
    await ensure_store_seeded(db, org_uuid)

    res = await db.execute(select(Product).where(Product.organization_id == org_uuid))
    all_products = list(res.scalars().all())

    type_terms = _expand_terms(query.product_type or "")
    extra_keywords: list[str] = []
    for kw in query.keywords:
        extra_keywords.extend(_expand_terms(kw))

    scored: list[tuple[int, dict[str, Any]]] = []
    for product in all_products:
        evaluated = _evaluate_product(product, query, type_terms, extra_keywords)
        if evaluated is not None:
            scored.append(evaluated)

    scored.sort(key=lambda pair: (pair[0], pair[1]["rating"]), reverse=True)
    if chat_results and query.size:
        scored = [(score, item) for score, item in scored
                  if not any(attr.startswith("Size") for attr in item["missing_attributes"])]
    if query.cheapest:
        scored.sort(key=lambda pair: pair[1]["price"])
    available = [item for _, item in scored if item["availability_status"] == "available"]
    if not chat_results:
        top_items = [item for _, item in scored[:limit]]
    elif available:
        top_items = available[:limit]
    elif scored and query.color and scored[0][1]["availability_status"] == "partial_match":
        # Prefer a single nearby shade over a list of unrelated colours.
        shades = {"black": ("charcoal", "graphite"), "blue": ("navy", "indigo"),
                  "white": ("ivory", "cream"), "red": ("burgundy", "maroon")}
        nearby = shades.get(query.color.lower(), ())
        alternatives = [item for _, item in scored if item["availability_status"] == "partial_match"
                        and any(shade in item["title"].lower() for shade in nearby)]
        top_items = alternatives[:1] or ([scored[0][1]] if not nearby else [])
    else:
        top_items = [item for _, item in scored[:limit]]

    lowest = None
    if not top_items and query.max_price is not None:
        relaxed = query.model_copy(update={"max_price": None, "in_stock_only": True})
        lowest = min((product.price for product in all_products
                      if (hit := _evaluate_product(product, relaxed, type_terms, extra_keywords))
                      and hit[1]["availability_status"] == "available"), default=None)
    return {
        "lowest_price": lowest,
        "total_catalog_checked": len(all_products),
        "matches": top_items,
        "exact_count": sum(1 for m in top_items if m["availability_status"] == "available"),
        "partial_count": sum(1 for m in top_items if m["availability_status"] == "partial_match"),
        "out_of_stock_count": sum(1 for m in top_items if m["availability_status"] == "out_of_stock"),
    }
