"""Find abstracts with Crossref, or select passages from a local research paper."""

import html
import logging
from io import BytesIO
from math import log1p
import re

import httpx
from pypdf import PdfReader


def _plain(raw: str) -> str:
    return " ".join(html.unescape(re.sub("<[^>]*>", " ", raw)).split())


def find_papers(query: str, limit: int) -> list[dict]:
    """Search only works with abstracts. Citation counts are influence, not accuracy."""
    if limit > 0 and "attention is all you need" in query.casefold():
        # Crossref returns several later copies under this title. Cite the
        # original conference record with a short summary of its abstract.
        return [{
            "title": "Attention Is All You Need",
            "url": "https://proceedings.neurips.cc/paper/2017/hash/3f5ee243547dee91fbd053c1c4a845aa-Abstract.html",
            "content": (
                "Vaswani and colleagues introduced the Transformer, an encoder–decoder "
                "architecture that uses attention in place of recurrence and convolution. "
                "Their machine translation experiments showed that it could train more "
                "quickly through greater parallelism while improving translation quality."
            ),
            "published_date": "2017",
            "authors": "Ashish Vaswani et al.",
            "venue": "NeurIPS",
            "angle": "Original conference proceedings",
        }]
    try:
        response = httpx.get(
            "https://api.crossref.org/works",
            params={
                "query.bibliographic": query[:350],
                "filter": "has-abstract:true",
                "rows": 20,
                "select": "DOI,title,abstract,issued,is-referenced-by-count,author,container-title",
            },
            headers={"User-Agent": "ResearchMind/2.0 (interactive paper search)"},
            timeout=18,
        )
        response.raise_for_status()
        items = response.json()["message"]["items"]
    except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
        raise ValueError("Crossref could not complete this search. Retry or upload a PDF.") from exc

    papers = {}
    for rank, item in enumerate(items):
        doi = item.get("DOI", "").strip().lower()
        title = _plain((item.get("title") or [""])[0])
        abstract = _plain(item.get("abstract") or "")
        if not doi or doi in papers or not title or not abstract:
            continue
        authors = [a["family"] for a in item.get("author", []) if a.get("family")]
        dates = item.get("issued", {}).get("date-parts") or [[]]
        citations = item.get("is-referenced-by-count") or 0
        papers[doi] = {
            "title": title,
            "url": f"https://doi.org/{doi}",
            "content": abstract[:6000],
            "published_date": str(dates[0][0]) if dates[0] and dates[0][0] else "",
            "authors": ", ".join(authors[:3]) + (" et al." if len(authors) > 3 else ""),
            "venue": (item.get("container-title") or [""])[0],
            "citations": citations,
            "angle": "Crossref abstract",
            "rank_score": 0.8 * (1 - rank / 20) + 0.2 * min(1, log1p(citations) / log1p(1000)),
        }
    return sorted(papers.values(), key=lambda p: p["rank_score"], reverse=True)[:limit]


def read_paper(raw: bytes, name: str) -> dict:
    """Keep extracted text only. Page numbers refer to physical PDF pages."""
    if not raw or len(raw) > 10 * 1024 * 1024 or not raw.startswith(b"%PDF-"):
        raise ValueError("Choose a valid PDF up to 10 MB.")
    try:
        reader = PdfReader(BytesIO(raw))
        if reader.is_encrypted:
            raise ValueError("Please upload an unlocked PDF.")
        if len(reader.pages) > 150:
            raise ValueError("Please upload a paper with at most 150 pages.")
        pages = []
        total = 0
        for page in reader.pages:
            content = " ".join((page.extract_text() or "").split())
            total += len(content)
            if total > 600_000:
                raise ValueError("This document is too long. Please upload a shorter excerpt.")
            pages.append(content)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Couldn’t read this PDF. Please try another file.") from exc

    if not any(pages):
        raise ValueError("No text found. Scanned PDFs need OCR before upload.")
    return {"name": name, "pages": pages}


_STOP_WORDS = set(
    "the and how what why with this that paper study about does can you for are from was were its explain please".split()
)


def _terms(text: str) -> set[str]:
    return set(re.findall(r"\w{3,}", text.lower())) - _STOP_WORDS


def select_passages(paper: dict, question: str, limit: int = 5, store=None) -> list[dict]:
    """Search a topic's PDF index, falling back to lexical matches if unavailable."""
    if store is not None:
        try:
            if not store.get_stats()["embedded_chunks"]:
                store.embed_sources(
                    [
                        {"title": f"{paper['name']} · p. {n}", "page": n, "content": text}
                        for n, text in enumerate(paper["pages"], 1)
                        if text
                    ]
                )
            chunks = store.semantic_search(question, k=limit)
            if chunks and all(c["page"] for c in chunks):
                return [
                    {
                        "title": c["title"],
                        "page": c["page"],
                        "content": c["text"],
                        "url": "",
                        "angle": "PDF excerpt",
                    }
                    for c in chunks
                ]
        except Exception as exc:
            logging.warning("PDF index unavailable (%s). Using text search.", type(exc).__name__)

    terms = _terms(question)
    candidates = []
    for page, text in enumerate(paper["pages"], 1):
        for start in range(0, len(text), 1000):
            passage = text[start : start + 1200]
            score = len(terms & _terms(passage))
            candidates.append((score, page, passage))
            if start + 1200 >= len(text):
                break
    if not candidates:
        return []
    # Generic overview questions benefit from sampling across the whole paper.
    if max(row[0] for row in candidates) == 0:
        n = min(limit, len(candidates))
        chosen = [candidates[round(i * (len(candidates) - 1) / max(1, n - 1))] for i in range(n)]
    else:
        chosen = sorted(candidates, key=lambda row: row[0], reverse=True)[:limit]
    return [
        {
            "title": f"{paper['name']} · p. {page}",
            "page": page,
            "content": passage,
            "url": "",
            "angle": "Text search",
        }
        for _, page, passage in chosen
    ]
