import re
import uuid
from typing import Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.search_schemas import ProductSearchQuery
from app.models.ecommerce import Product
from app.services.ecommerce_seed import ensure_store_seeded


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

TYPE_SYNONYMS: dict[str, list[str]] = {
    "shirt": ["shirt", "oxford"],
    "tshirt": ["t-shirt", "tee", "activewear"],
    "t-shirt": ["t-shirt", "tee", "activewear"],
    "tee": ["t-shirt", "tee"],
    "jeans": ["jeans", "denim"],
    "pant": ["jeans", "denim"],
    "pants": ["jeans", "denim"],
    "trousers": ["jeans", "denim"],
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
    "purifier": ["purifier", "hepa"],
}


def _token_match(needle: str, haystack: str) -> bool:
    """Case-insensitive boundary-aware token match so 'L' does not match 'XL' or 'Black'."""
    n = re.sub(r"\s+", " ", needle.strip().lower())
    if not n:
        return False
    h = re.sub(r"\s+", " ", haystack.lower())
    pattern = r"(?:^|[\s/,_(\-])" + re.escape(n) + r"(?:$|[\s/,_)\-])"
    if re.search(pattern, h):
        return True
    # Compact form match for weight/waist specs like '2kg' vs '2 kg', '32' vs '32W'
    n_compact = n.replace(" ", "")
    h_compact = h.replace(" ", "")
    if re.search(r"^\d+$", n_compact):
        return bool(
            re.search(rf"(?:^|[\s/,_-])(?:us\s*)?{re.escape(n_compact)}w?(?:$|[\s/,_-])", h)
        )
    if re.search(r"^\d+(?:kg|g|gb|tb|inch)$", n_compact):
        return n_compact in h_compact
    return False


def _collect_variant_strings(product: Product) -> dict[str, list[str]]:
    by_name: dict[str, list[str]] = {}
    for v in product.variants or []:
        vname = str(v.get("name", "Option"))
        opts = [str(o) for o in (v.get("options") or [])]
        by_name[vname] = opts
    return by_name


def _match_size(requested_size: str, product: Product) -> tuple[bool, str | None]:
    """Check whether requested_size exists inside variants, title, or specs."""
    req = requested_size.strip().lower()
    candidates = SIZE_ALIASES.get(req, [req])
    variant_map = _collect_variant_strings(product)

    all_options = [opt for opts in variant_map.values() for opt in opts]
    for opt in all_options:
        for cand in candidates:
            if _token_match(cand, opt):
                return True, opt

    text_pool = " | ".join(
        [product.title, product.subcategory]
        + [f"{k}: {v}" for k, v in (product.specs or {}).items()]
    )
    for cand in candidates:
        if _token_match(cand, text_pool):
            return True, requested_size
    return False, None


def _match_attribute(requested_val: str, product: Product) -> tuple[bool, str | None]:
    """Check whether requested color/flavor/edition matches title, variants, specs, or description."""
    req = requested_val.strip().lower()
    if not req:
        return False, None
    variant_map = _collect_variant_strings(product)
    for opts in variant_map.values():
        for opt in opts:
            if _token_match(req, opt) or req in opt.lower():
                return True, opt

    for field in [product.title, product.subcategory, product.description]:
        if _token_match(req, field) or req in field.lower():
            return True, requested_val

    for val in (product.specs or {}).values():
        sval = str(val)
        if _token_match(req, sval) or req in sval.lower():
            return True, sval

    return False, None


def _expanded_terms(text: str) -> list[str]:
    low = text.strip().lower()
    if not low:
        return []
    terms = [low]
    if low in TYPE_SYNONYMS:
        terms.extend(TYPE_SYNONYMS[low])
    else:
        for word in re.findall(r"[a-z0-9\-]+", low):
            if word in TYPE_SYNONYMS:
                terms.extend(TYPE_SYNONYMS[word])
            elif len(word) >= 3:
                terms.append(word.rstrip("s") if len(word) > 4 and word.endswith("s") else word)
    seen = set()
    ordered = []
    for t in terms:
        if t not in seen:
            seen.add(t)
            ordered.append(t)
    return ordered


async def search_store_inventory(
    db: AsyncSession,
    organization_id: str | uuid.UUID,
    query: ProductSearchQuery,
    limit: int = 8,
) -> dict[str, Any]:
    """
    Search live ShopSphere Product inventory and check exact stock & variant availability
    (size, color, flavor/edition, brand, product_type, category, and price ceiling).
    """
    org_uuid = uuid.UUID(str(organization_id))
    await ensure_store_seeded(db, org_uuid)

    res = await db.execute(
        select(Product).where(Product.organization_id == org_uuid)
    )
    all_products = list(res.scalars().all())

    type_terms = _expanded_terms(query.product_type or "")
    extra_keywords = []
    for kw in query.keywords:
        extra_keywords.extend(_expanded_terms(kw))

    scored: list[tuple[int, dict[str, Any]]] = []

    for prod in all_products:
        searchable = " ".join(
            [
                prod.title,
                prod.brand,
                prod.category,
                prod.subcategory,
                prod.description,
                " ".join(prod.highlights or []),
                " ".join(f"{k} {v}" for k, v in (prod.specs or {}).items()),
                " ".join(opt for v in (prod.variants or []) for opt in (v.get("options") or [])),
            ]
        ).lower()

        score = 0
        matched_attrs: list[str] = []
        missing_attrs: list[str] = []

        # 1. Category / Department filter match
        if query.category:
            if query.category.lower() in prod.category.lower() or prod.category.lower() in query.category.lower():
                score += 18
                matched_attrs.append(f"Category: {prod.category}")

        # 2. Brand match
        if query.brand:
            if query.brand.lower() in prod.brand.lower() or query.brand.lower() in prod.title.lower():
                score += 30
                matched_attrs.append(f"Brand: {prod.brand}")
            else:
                missing_attrs.append(f"Brand '{query.brand}'")

        # 3. Product Type / Core Noun match (highest relevance weight)
        type_hit = False
        for term in type_terms:
            if term in prod.subcategory.lower() or term in prod.title.lower():
                score += 40
                type_hit = True
            elif term in searchable:
                score += 20
                type_hit = True
        if type_terms and type_hit:
            matched_attrs.append(f"Type: {prod.subcategory}")

        # 4. General keywords match
        kw_hits = 0
        for kw in extra_keywords:
            if kw in prod.title.lower():
                score += 14
                kw_hits += 1
            elif kw in searchable:
                score += 7
                kw_hits += 1

        # If caller explicitly asked for a product type or keywords, skip unrelated items
        if (type_terms or extra_keywords) and not type_hit and kw_hits == 0:
            if not (query.brand and query.brand.lower() in prod.brand.lower()):
                continue

        # 5. Color / Edition match
        if query.color:
            c_ok, c_val = _match_attribute(query.color, prod)
            if c_ok:
                score += 28
                matched_attrs.append(f"Color/Finish: {c_val}")
            else:
                missing_attrs.append(f"Color '{query.color}'")

        # 6. Size / Capacity match
        if query.size:
            s_ok, s_val = _match_size(query.size, prod)
            if s_ok:
                score += 28
                matched_attrs.append(f"Size/Spec: {s_val}")
            else:
                missing_attrs.append(f"Size '{query.size}'")

        # 7. Flavor / Edition match
        if query.flavor_or_edition:
            f_ok, f_val = _match_attribute(query.flavor_or_edition, prod)
            if f_ok:
                score += 22
                matched_attrs.append(f"Variant: {f_val}")
            else:
                missing_attrs.append(f"Edition '{query.flavor_or_edition}'")

        # 8. Price range checks
        if query.max_price is not None:
            if prod.price <= query.max_price:
                score += 12
                matched_attrs.append(f"Price ${prod.price:.2f} <= ${query.max_price:.2f}")
            else:
                missing_attrs.append(f"Price <= ${query.max_price:.2f} (is ${prod.price:.2f})")

        if query.min_price is not None and prod.price < query.min_price:
            missing_attrs.append(f"Price >= ${query.min_price:.2f} (is ${prod.price:.2f})")

        # Determine final per-item availability verdict
        if prod.stock_qty <= 0:
            avail_status = "out_of_stock"
            avail_reason = "Matched catalog item, but currently out of stock (0 units)."
        elif missing_attrs:
            avail_status = "partial_match"
            avail_reason = f"In stock ({prod.stock_qty} units), but differs on: {', '.join(missing_attrs)}."
        else:
            avail_status = "available"
            avail_reason = (
                f"In stock ({prod.stock_qty} units available) matching all requested details."
                if prod.stock_qty > 15
                else f"Low stock: only {prod.stock_qty} units left — available for immediate dispatch."
            )

        if query.in_stock_only and prod.stock_qty <= 0:
            continue

        # Sort exact available hits ahead of partial hits and out-of-stock hits
        rank_bonus = 50 if avail_status == "available" else (15 if avail_status == "partial_match" else 0)
        if prod.is_bestseller:
            rank_bonus += 4

        scored.append(
            (
                score + rank_bonus,
                {
                    "id": str(prod.id),
                    "slug": prod.slug,
                    "sku": prod.sku,
                    "title": prod.title,
                    "brand": prod.brand,
                    "category": prod.category,
                    "subcategory": prod.subcategory,
                    "price": float(prod.price),
                    "mrp": float(prod.mrp),
                    "discount_percent": int(prod.discount_percent),
                    "rating": float(prod.rating),
                    "review_count": int(prod.review_count),
                    "stock_qty": int(prod.stock_qty),
                    "image_url": prod.image_url,
                    "variants": prod.variants or [],
                    "specs": prod.specs or {},
                    "warranty_months": int(prod.warranty_months),
                    "return_window_days": int(prod.return_window_days),
                    "delivery_days": int(prod.delivery_days),
                    "cash_on_delivery": bool(prod.cash_on_delivery),
                    "availability_status": avail_status,
                    "availability_reason": avail_reason,
                    "matched_attributes": matched_attrs,
                    "missing_attributes": missing_attrs,
                },
            )
        )

    scored.sort(key=lambda pair: (pair[0], pair[1]["rating"]), reverse=True)
    top_items = [item for _, item in scored[:limit]]

    exact_matches = [m for m in top_items if m["availability_status"] == "available"]
    partial_matches = [m for m in top_items if m["availability_status"] == "partial_match"]
    out_of_stock_matches = [m for m in top_items if m["availability_status"] == "out_of_stock"]

    return {
        "total_catalog_checked": len(all_products),
        "matches": top_items,
        "exact_count": len(exact_matches),
        "partial_count": len(partial_matches),
        "out_of_stock_count": len(out_of_stock_matches),
    }
