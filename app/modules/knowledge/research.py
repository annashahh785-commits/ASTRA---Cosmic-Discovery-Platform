"""Lightweight live research lookup using the public arXiv Atom API."""
import logging
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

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
}


def needs_live_research(question: str) -> bool:
    text = (question or "").lower()
    return any(term in text for term in RECENCY_TERMS)


def search_arxiv_astronomy(question: str, limit: int = 4) -> list[Document]:
    """Return relevant scholarly abstracts; fail gracefully when the API is offline."""
    words = re.findall(r"[A-Za-z0-9]+", question or "")
    terms = [word.lower() for word in words if len(word) > 2 and word.lower() not in _STOP_WORDS]
    terms = list(dict.fromkeys(terms))[:7]
    if not terms:
        return []

    # arXiv's API expects a field-qualified term for each boolean clause.
    query = " AND ".join(f"all:{term}" for term in terms)
    params = urllib.parse.urlencode({
        "search_query": query,
        "start": 0,
        "max_results": limit,
        "sortBy": "relevance",
        "sortOrder": "descending",
    })
    url = f"https://export.arxiv.org/api/query?{params}"
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ASTRA-Space-Research/1.0 (educational astronomy assistant)"},
    )

    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            payload = response.read(1_500_000)
        root = ET.fromstring(payload)
    except Exception as exc:
        logger.warning("Live arXiv lookup unavailable: %s", type(exc).__name__)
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
            author.findtext("atom:name", default="", namespaces=ATOM)
            for author in entry.findall("atom:author", ATOM)
        ]
        documents.append(Document(
            page_content=(
                f"Research paper: {title}\n"
                f"Published: {published}\n"
                f"Authors: {', '.join(name for name in authors[:5] if name)}\n"
                f"Abstract: {summary}"
            ),
            metadata={
                "organization": "arXiv",
                "source_title": title,
                "source_url": paper_id,
                "published": published,
            },
        ))
    return documents
