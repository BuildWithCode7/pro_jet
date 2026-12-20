"""Read-only arXiv search shared by chat, supervisor and the research API."""
import asyncio
import re
import time
from collections import OrderedDict
from typing import Literal

import httpx
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
from langchain_core.tools import tool
from pydantic import BaseModel, Field
from app.services.tracing import observation, step, update, summary

ATOM = "{http://www.w3.org/2005/Atom}"
ENDPOINT = "https://export.arxiv.org/api/query"
PAPER_ID = re.compile(r"(?:\d{4}\.\d{4,5}|[a-zA-Z.-]+/\d{7})(?:v\d+)?")
COMMAND = re.compile(
    r"^\s*(?:please\s+)?(?:(?:find|show|search(?: for)?|look up|list|get)\s+(?:me\s+)?)?"
    r"(?:(?:the\s+)?(?:recent|latest|newest)\s+)?"
    r"(?:/?arxiv\b(?:\s+(?:papers?|articles?))?|(?:research |academic |scientific )?(?:papers?|preprints?|studies)\s+(?:on|about|for)\b|/research\b)"
    r"[\s:,-]*(?:(?:on|about|for)\s+)?(.*)$", re.I)
_cache = OrderedDict()
_lock = asyncio.Lock()
_next_request = 0.0


class ResearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=300)
    limit: int = Field(default=5, ge=1, le=10)
    sort: Literal["relevance", "submittedDate"] = "relevance"


class ResearchError(Exception):
    pass


def parse_command(message):
    match = COMMAND.fullmatch(message.strip())
    if not match:
        return None
    return match[1].strip(), ("submittedDate" if re.search(r"\b(latest|newest|recent)\b", message, re.I) else "relevance")


def parameters(query, limit, sort):
    query = query.strip()
    if not query or len(query) > 300 or re.search(r"@|https?://|\bORD-\d+|(?:\d[ -]?){12,}", query, re.I):
        raise ValueError("Use a public topic or arXiv ID, without personal or order details.")
    if PAPER_ID.fullmatch(query):
        return {"id_list": query, "max_results": 1}
    terms = [w for w in re.findall(r"[\w-]+", query) if w.lower() not in {"and", "or", "the", "of", "in", "on", "for"}]
    if not terms:
        raise ValueError("Enter a research topic, for example /arxiv graph neural networks.")
    return {"search_query": " AND ".join(f'all:"{w}"' for w in terms),
            "max_results": limit, "sortBy": sort, "sortOrder": "descending"}


def parse_feed(content):
    root = ElementTree.fromstring(content)
    if root.tag != ATOM + "feed":
        raise ResearchError("Unexpected response from arXiv.")
    papers = []
    for entry in root.findall(ATOM + "entry"):
        def field(name):
            return " ".join(entry.findtext(ATOM + name, "").split())

        identifier = field("id").split("/abs/")[-1]
        if not PAPER_ID.fullmatch(identifier) or not field("title"):
            raise ResearchError("arXiv returned an invalid record.")
        papers.append({
            "id": identifier, "title": field("title"), "published": field("published")[:10],
            "authors": [a.text.strip() for a in entry.findall(f"{ATOM}author/{ATOM}name") if a.text],
            "abstract": field("summary"),
            "url": f"https://arxiv.org/abs/{identifier}", "pdf": f"https://arxiv.org/pdf/{identifier}",
        })
    return papers


async def fetch_feed(params):
    async with httpx.AsyncClient(timeout=12, headers={"User-Agent": "ShopSphere-Research/1.0"}) as client:
        async with client.stream("GET", ENDPOINT, params=params) as response:
            response.raise_for_status()
            data = bytearray()
            async for chunk in response.aiter_bytes():
                data.extend(chunk)
                if len(data) > 2_000_000:
                    raise ResearchError("arXiv response exceeded the size limit.")
            return parse_feed(bytes(data))


@tool
@step("arxiv-search", "tool")
async def search_arxiv(query: str, limit: int = 5, sort: str = "relevance") -> list[dict]:
    """Find arXiv preprints by public topic or paper ID. Sort by relevance or submittedDate."""
    global _next_request
    request = ResearchRequest(query=query, limit=limit, sort=sort)
    params = parameters(request.query, request.limit, request.sort)
    key = tuple(params.items())
    cached = _cache.get(key)
    if cached and cached[0] > time.monotonic():
        return cached[1]
    if _lock.locked() or time.monotonic() < _next_request:
        raise ResearchError("arXiv is busy. Wait a few seconds and try again.")
    async with _lock:
        try:
            papers = await fetch_feed(params)
        except (httpx.HTTPError, ElementTree.ParseError, DefusedXmlException) as exc:
            raise ResearchError("arXiv is unavailable. Please try again later.") from exc
        finally:
            _next_request = time.monotonic() + 3
        _cache[key] = (time.monotonic() + 900, papers)
        if len(_cache) > 64:
            _cache.popitem(last=False)
        return papers


async def research_reply(topic, sort="relevance", limit=5):
    papers = await search_arxiv.ainvoke({"query": topic, "sort": sort, "limit": limit})
    reply = ("arXiv preprints may not have been peer reviewed." if papers
             else "No matching arXiv papers found. Try fewer keywords or an arXiv ID.")
    return {"reply": reply, "papers": papers}


async def research_turn(user, topic, sort="relevance", limit=5, *, session=None):
    with observation("shopsphere-research", "agent", user=user, session=session,
                     input={"query_chars": len(topic), "limit": limit}) as span:
        result = await research_reply(topic, sort, limit)
        update(span, output=summary(result))
        return result
