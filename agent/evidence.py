"""Structural citation checks. These checks do not establish factual support."""

import re
from urllib.parse import urlsplit

CITATION = re.compile(r"\[\s*(?:source\s*|s)?(\d{1,6})\s*\]", re.I)
LINK = re.compile(r"https?://[^\s<>\])]+", re.I)


def safe_url(url: str) -> bool:
    try:
        parsed = urlsplit(url)
        return parsed.scheme in ("http", "https") and bool(parsed.hostname)
    except ValueError:
        return False


def check_references(report: str, sources: list[dict]) -> tuple[str, dict]:
    """Map inline IDs and URLs to the exact list passed to the model."""
    urls = {s["url"]: i for i, s in enumerate(sources, 1) if s.get("url")}
    cited, unresolved = set(), 0

    def reference(number):
        nonlocal unresolved
        if 1 <= number <= len(sources):
            cited.add(number)
            return f"[S{number}]"
        unresolved += 1
        return "(unmatched reference)"

    def replace_url(match):
        url = match.group().rstrip(".,;:")
        return reference(urls.get(url, 0)) + match.group()[len(url) :]

    body = re.split(r"(?im)^##\s+Sources Used\s*$", report, maxsplit=1)[0].strip()
    body = re.sub(r"!?\[([^\]]+)\]\(([^)]+)\)", r"\1 \2", body)
    # GPT-OSS also emits lenticular and full-width brackets around source IDs.
    body = body.translate(str.maketrans("【】［］", "[][]"))
    body = re.sub(
        r"\[(S\d{1,6}(?:\s*,\s*S\d{1,6})+)\]",
        lambda m: " ".join(f"[{part.strip()}]" for part in m[1].split(",")),
        body,
        flags=re.I,
    )
    body = CITATION.sub(lambda m: reference(int(m[1])), body)
    body = LINK.sub(replace_url, body)
    return body, {"cited": sorted(cited), "unresolved": unresolved, "available": len(sources)}


def bibliography(sources: list[dict]) -> str:
    """Build the export bibliography from retrieved records, not model text."""
    return "\n".join(
        f"- [S{i}] {source['title']}" + (f" — {source['url']}" if source.get("url") else "")
        for i, source in enumerate(sources, 1)
    )
