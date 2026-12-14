"""Best-effort live astronomy research from public web and scholarly indexes."""
import logging
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse, parse_qs

from bs4 import BeautifulSoup
from langchain_core.documents import Document

logger = logging.getLogger(__name__)

ATOM = {"atom": "http://www.w3.org/2005/Atom"}
RECENCY_TERMS = (
    "latest", "recent", "new discovery", "newly discovered", "this year",
    "current", "2025", "2026", "2027", "latest research", "recent paper",
)
_STOP_WORDS = {
    "about", "after", "also", "and", "are", "can", "does", "explain", "find",
    "for", "from", "give", "have", "how", "into", "latest", "more", "most",
    "new", "recent", "show", "tell", "that", "the", "their", "there", "these",
    "this", "those", "what", "when", "where", "which", "who", "why", "with",
    "space", "astronomy", "astronomical", "universe",
}


def needs_live_research(question: str) -> bool:
    text = (question or "").lower()
    return any(term in text for term in RECENCY_TERMS)


def _request(url: str, timeout: int = 6) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ASTRA-Space-Research/1.0 (educational research assistant)"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(1_500_000)


def search_arxiv_astronomy(question: str, limit: int = 3) -> list[Document]:
    words = re.findall(r"[A-Za-z0-9]+", question or "")
    terms = [w.lower() for w in words if len(w) > 2 and w.lower() not in _STOP_WORDS]
    terms = list(dict.fromkeys(terms))[:6]
    if not terms:
        return []
    query = " OR ".join(f"all:{term}" for term in terms)
    params = urllib.parse.urlencode({
        "search_query": query, "start": 0, "max_results": limit,
        "sortBy": "relevance", "sortOrder": "descending",
    })
    try:
        root = ET.fromstring(_request(f"https://export.arxiv.org/api/query?{params}", 6))
    except Exception as exc:
        logger.info("arXiv lookup unavailable: %s", type(exc).__name__)
        return []

    documents = []
    for entry in root.findall("atom:entry", ATOM):
        title = " ".join(entry.findtext("atom:title", default="", namespaces=ATOM).split())
        summary = " ".join(entry.findtext("atom:summary", default="", namespaces=ATOM).split())
        paper_id = entry.findtext("atom:id", default="", namespaces=ATOM)
        published = entry.findtext("atom:published", default="", namespaces=ATOM)
        if not title or not summary or not paper_id:
            continue
        authors = [
            a.findtext("atom:name", default="", namespaces=ATOM)
            for a in entry.findall("atom:author", ATOM)
        ]
        documents.append(Document(
            page_content=f"Title: {title}\nPublished: {published}\nAuthors: {', '.join(authors[:5])}\nAbstract: {summary}",
            metadata={
                "organization": "arXiv", "source_title": title,
                "source_url": paper_id, "published": published,
            },
        ))
    return documents


def search_public_web(question: str, limit: int = 4) -> list[Document]:
    """Search public web results; search snippets are leads, not proof by themselves."""
    query = urllib.parse.quote_plus(f"{question} astronomy astrophysics space science")
    try:
        html = _request(f"https://html.duckduckgo.com/html/?q={query}", 6).decode("utf-8", "replace")
        soup = BeautifulSoup(html, "html.parser")
    except Exception as exc:
        logger.info("Public web lookup unavailable: %s", type(exc).__name__)
        return []

    documents = []
    for result in soup.select(".result"):
        anchor = result.select_one(".result__a")
        snippet = result.select_one(".result__snippet")
        if not anchor or not snippet:
            continue
        href = anchor.get("href", "")
        parsed = urlparse(href)
        if "duckduckgo.com" in parsed.netloc:
            href = parse_qs(parsed.query).get("uddg", [href])[0]
        target = urlparse(href)
        if target.scheme not in ("http", "https") or not target.netloc:
            continue
        title = " ".join(anchor.get_text(" ", strip=True).split())
        summary = " ".join(snippet.get_text(" ", strip=True).split())
        if not title or not summary:
            continue
        host = target.netloc.lower().removeprefix("www.")
        documents.append(Document(
            page_content=f"Public web search result. This snippet is a discovery lead and must be checked against the linked source.\nTitle: {title}\nSnippet: {summary}",
            metadata={
                "organization": host, "source_title": title,
                "source_url": href, "published": "",
            },
        ))
        if len(documents) >= limit:
            break
    return documents


def search_astronomy(question: str, limit: int = 6) -> list[Document]:
    """Search the public web and scholarly literature for every astronomy query."""
    with ThreadPoolExecutor(max_workers=2) as pool:
        web_future = pool.submit(search_public_web, question, 4)
        paper_future = pool.submit(search_arxiv_astronomy, question, 3)
        web_docs = web_future.result()
        paper_docs = paper_future.result()

    combined = []
    seen = set()
    for document in web_docs + paper_docs:
        url = document.metadata.get("source_url")
        if url and url not in seen:
            combined.append(document)
            seen.add(url)
        if len(combined) >= limit:
            break
    return combined
