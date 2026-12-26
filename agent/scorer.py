"""
Source Scorer — Deduplicates, evaluates, and ranks search results based on
recency, relevance, and domain credibility.
"""

from datetime import datetime
from typing import Optional
from urllib.parse import urlparse


# Domain credibility tiers
TIER_1_DOMAINS = {
    "arxiv.org": 95,
    "nature.com": 95,
    "science.org": 95,
    "ieee.org": 92,
    "acm.org": 92,
    "scholar.google.com": 90,
    "pubmed.ncbi.nlm.nih.gov": 93,
    "nih.gov": 92,
    "nejm.org": 95,
    "thelancet.com": 94,
}

TIER_2_DOMAINS = {
    "reuters.com": 88,
    "bbc.com": 87,
    "bbc.co.uk": 87,
    "nytimes.com": 86,
    "theguardian.com": 85,
    "washingtonpost.com": 85,
    "apnews.com": 88,
    "bloomberg.com": 87,
    "economist.com": 86,
    "ft.com": 86,
}

TIER_3_DOMAINS = {
    "techcrunch.com": 80,
    "wired.com": 80,
    "arstechnica.com": 79,
    "theverge.com": 78,
    "technologyreview.com": 82,
    "venturebeat.com": 76,
    "zdnet.com": 75,
    "cnet.com": 74,
    "engadget.com": 73,
    "towardsdatascience.com": 72,
    "medium.com": 55,
    "forbes.com": 74,
    "cnbc.com": 76,
}

TIER_4_DOMAINS = {
    "github.com": 72,
    "stackoverflow.com": 68,
    "wikipedia.org": 72,
    "huggingface.co": 76,
    "openai.com": 82,
    "anthropic.com": 82,
    "deepmind.google": 84,
    "ai.google": 82,
    "microsoft.com": 76,
    "aws.amazon.com": 75,
}

ALL_KNOWN_DOMAINS = {
    **TIER_1_DOMAINS,
    **TIER_2_DOMAINS,
    **TIER_3_DOMAINS,
    **TIER_4_DOMAINS,
}


def extract_domain(url: str) -> str:
    """Return a clean domain name (without www.) for display and scoring."""
    try:
        return urlparse(url).netloc.lower().replace("www.", "")
    except Exception:
        return ""


def _normalize_url(url: str) -> str:
    """Normalize a URL for deduplication across search angles."""
    try:
        parsed = urlparse(url.strip())
        host = parsed.netloc.lower().replace("www.", "")
        path = parsed.path.rstrip("/")
        return f"{host}{path}"
    except Exception:
        return url.strip().lower()


def _get_domain_score(url: str) -> int:
    """Score a URL based on its domain credibility (0-100)."""
    domain = extract_domain(url)
    if not domain:
        return 35

    if domain in ALL_KNOWN_DOMAINS:
        return ALL_KNOWN_DOMAINS[domain]

    for known_domain, score in ALL_KNOWN_DOMAINS.items():
        if domain.endswith("." + known_domain):
            return max(score - 5, 40)

    if domain.endswith(".edu"):
        return 85
    if domain.endswith(".gov"):
        return 88
    if domain.endswith(".org"):
        return 62

    return 45


def _get_recency_score(published_date: str) -> int:
    """Score based on how recent the source is (0-100)."""
    if not published_date:
        return 50

    date_formats = [
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S.%fZ",
        "%Y-%m-%d",
        "%B %d, %Y",
        "%b %d, %Y",
        "%d %B %Y",
        "%d %b %Y",
    ]

    pub_date = None
    cleaned = published_date.strip()
    for fmt in date_formats:
        try:
            pub_date = datetime.strptime(cleaned, fmt)
            break
        except ValueError:
            continue

    if pub_date is None:
        return 50

    days_old = max(0, (datetime.now() - pub_date).days)
    if days_old <= 7:
        return 100
    if days_old <= 30:
        return 90
    if days_old <= 90:
        return 80
    if days_old <= 180:
        return 70
    if days_old <= 365:
        return 60
    if days_old <= 730:
        return 45
    return 30


def _get_relevance_score(tavily_score: Optional[float]) -> int:
    """Convert Tavily's relevance score (0-1) to a 0-100 integer."""
    if tavily_score is None:
        return 50
    try:
        score = float(tavily_score)
        if 0 <= score <= 1:
            return int(round(score * 100))
        if 0 <= score <= 100:
            return int(round(score))
        return 50
    except (ValueError, TypeError):
        return 50


def score_sources(
    sources: list[dict],
    weights: Optional[dict] = None,
    top_k: int = 5,
    min_threshold: float = 40.0,
) -> list[dict]:
    """
    Deduplicate, score, and rank search result sources.

    Returns:
        Top-k unique sources sorted by credibility_score descending.
    """
    if weights is None:
        weights = {"recency": 0.25, "relevance": 0.40, "domain": 0.35}

    # Deduplicate by normalized URL, keeping the highest raw relevance score
    deduped: dict[str, dict] = {}
    for source in sources:
        url = source.get("url", "")
        norm = _normalize_url(url) if url else source.get("title", "")
        existing = deduped.get(norm)
        if existing is None or _get_relevance_score(source.get("score")) > _get_relevance_score(
            existing.get("score")
        ):
            deduped[norm] = source

    scored = []
    for source in deduped.values():
        recency = _get_recency_score(source.get("published_date", ""))
        relevance = _get_relevance_score(source.get("score"))
        domain = _get_domain_score(source.get("url", ""))

        credibility = (
            weights["recency"] * recency
            + weights["relevance"] * relevance
            + weights["domain"] * domain
        )

        scored.append({
            **source,
            "domain": extract_domain(source.get("url", "")),
            "recency_score": recency,
            "relevance_score": relevance,
            "domain_score": domain,
            "credibility_score": round(credibility, 1),
        })

    filtered = [s for s in scored if s["credibility_score"] >= min_threshold]
    if not filtered and scored:
        # Fallback to best available if all fell slightly below threshold
        filtered = scored

    filtered.sort(key=lambda x: x["credibility_score"], reverse=True)
    return filtered[:top_k]
