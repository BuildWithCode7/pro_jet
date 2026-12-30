"""Rank catalog pairs without sending customer data to a model."""
import json
import re
from decimal import Decimal
from pathlib import Path
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from app.agents.search_agent.shopping import bounds

# Colour descriptions refer to the catalog photos, including common shopper synonyms.
PALETTE = {
    "urbanweave-cotton-hoodie": "green olive forest",
    "urbanweave-hoodie-burgundy": "burgundy maroon red",
    "urbanweave-hoodie-navy": "navy blue",
    "urbanweave-hoodie-sandstone": "sandstone brown",
    "threadcraft-oxford-button-shirt": "blue sky",
    "threadcraft-oxford-sage": "green sage mint",
    "threadcraft-oxford-blush": "pink rose blush",
    "threadcraft-oxford-charcoal": "grey gray charcoal",
    "denimforge-slim-stretch-jeans": "indigo blue navy",
    "denimforge-jeans-charcoal": "charcoal black graphite",
    "denimforge-jeans-vintage": "blue vintage",
}
COLOURS = set(" ".join(PALETTE.values()).split()) | {"white", "yellow", "purple", "orange", "beige"}
SCORES = Path(__file__).with_name("fashion_scores.json")


class StyleState(TypedDict, total=False):
    products: list
    prompt: str
    size: str
    waist: str
    keep: str
    pairs: list
    looks: list


def pair(state):
    text = state["prompt"].lower()
    low, high = bounds(text) or (None, None)
    colours = {}
    for colour, item in re.findall(r"\b([a-z]+)\s+(shirts?|tops?|hoodies?|jeans|bottoms|pants)\b", text):
        if colour in COLOURS:
            colours[item in ("jeans", "bottoms", "pants")] = colour
    tops, jeans = [], []
    for p in state["products"]:
        if p.stock_qty < 1 or p.slug not in PALETTE or p.image_url != f"/products/{p.slug}.jpg":
            continue
        bottom = p.subcategory == "Jeans & Bottoms"
        if bottom in colours and colours[bottom] not in PALETTE[p.slug].split():
            continue
        if not bottom and p.subcategory not in ("Shirts", "Hoodies & Sweatshirts"):
            continue
        size = state.get("waist" if bottom else "size")
        if size and not any(size in v["options"] for v in p.variants if v["name"] in ("Size", "Waist")):
            continue
        if not bottom:
            if re.search(r"\bhoodies?\b", text) and p.subcategory == "Shirts":
                continue
            if re.search(r"\bshirts?\b", text) and p.subcategory != "Shirts":
                continue
        (jeans if bottom else tops).append(p)
    pairs = []
    for t in tops:
        for b in jeans:
            price = Decimal(str(t.price)) + Decimal(str(b.price))
            if low is not None and price < low or high is not None and price > high:
                continue
            if state.get("keep") and state["keep"] not in (t.slug, b.slug):
                continue
            pairs.append((t, b))
    return {"pairs": pairs}


def rank(state):
    words = set(re.findall("[a-z]+", state["prompt"].lower()))
    smart = words & {"office", "formal", "farewell", "smart", "work", "date"}
    relaxed = words & {"street", "streetwear", "cozy", "winter", "sporty"}
    scores = json.loads(SCORES.read_text()) if SCORES.exists() else {}

    def score(items):
        top, bottom = items
        tokens = set(re.findall("[a-z]+", " ".join(
            p.title + " " + PALETTE[p.slug] for p in items).lower()))
        style = smart and top.subcategory == "Shirts" or relaxed and top.subcategory != "Shirts"
        visual = scores.get(top.slug, {}).get(bottom.slug, 0)
        # Prefer contrast between dark denim and lighter tops.
        light = top.slug in {"threadcraft-oxford-button-shirt", "threadcraft-oxford-sage",
                             "threadcraft-oxford-blush", "threadcraft-oxford-charcoal"}
        contrast = light != (bottom.slug == "denimforge-jeans-vintage")
        return (len(words & tokens), bool(style), contrast, visual, top.rating + bottom.rating,
                -top.price - bottom.price)

    looks = []
    seen = set()
    for t, b in sorted(state["pairs"], key=score, reverse=True):
        if not state.get("keep") and t.slug in seen:
            continue
        seen.add(t.slug)
        looks.append([t, b])
        if len(looks) == 3:
            break
    return {"looks": looks}


graph = StateGraph(StyleState)
graph.add_node("availability", pair)
graph.add_node("style", rank)
graph.add_edge(START, "availability")
graph.add_edge("availability", "style")
graph.add_edge("style", END)
stylist = graph.compile()
