"""
Web search utilities using Tavily API with parallel multi-angle execution.
"""

import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional
from tavily import TavilyClient
from dotenv import load_dotenv

from agent.llm import MissingAPIKeyError

load_dotenv()


def get_tavily_api_key(override_key: Optional[str] = None) -> str:
    """Resolve Tavily API key from override or environment."""
    key = (override_key or os.getenv("TAVILY_API_KEY") or "").strip()
    if not key:
        raise MissingAPIKeyError(
            "TAVILY_API_KEY is not set. Add it to your .env file, deployment environment, "
            "or enter it in the API Keys panel."
        )
    return key


def search_web(
    query: str,
    max_results: int = 5,
    api_key: Optional[str] = None,
    angle_label: Optional[str] = None,
) -> list[dict]:
    """
    Single-query web search via Tavily.

    Returns:
        List of dicts with title, url, content, published_date, score, angle.
    """
    resolved_key = get_tavily_api_key(api_key)
    client = TavilyClient(api_key=resolved_key)

    response = client.search(
        query=query,
        search_depth="advanced",
        max_results=max_results,
        include_raw_content=True,
    )

    results = []
    for r in response.get("results", []):
        # Lead with the query-specific passage. Full pages often start with navigation.
        snippet = (r.get("content") or "").strip()
        raw = (r.get("raw_content") or "").strip()
        content = snippet + "\n\n" + raw if snippet and raw and not raw.startswith(snippet) else raw or snippet
        results.append({
            "title": r.get("title", "") or "Untitled Source",
            "url": r.get("url", ""),
            "content": content,
            "published_date": r.get("published_date", ""),
            "score": r.get("score", 0.5),
            "angle": angle_label or query,
        })

    return results


def multi_search(
    sub_questions: list[str],
    max_results: int = 4,
    api_key: Optional[str] = None,
) -> dict:
    """
    Search multiple sub-questions in parallel and group results by research angle.
    """
    resolved_key = get_tavily_api_key(api_key)
    result: dict[str, dict] = {}

    def _run_angle(idx: int, question: str) -> tuple[str, dict]:
        angle_key = f"angle_{idx}"
        try:
            sources = search_web(
                question,
                max_results=max_results,
                api_key=resolved_key,
                angle_label=f"Angle {idx}",
            )
        except Exception as exc:
            print(f"[Search] Error on {angle_key}: {type(exc).__name__}")
            sources = []
        return angle_key, {"sub_question": question, "sources": sources}

    with ThreadPoolExecutor(max_workers=min(3, max(1, len(sub_questions)))) as executor:
        futures = [
            executor.submit(_run_angle, i, q)
            for i, q in enumerate(sub_questions, 1)
        ]
        for future in as_completed(futures):
            angle_key, data = future.result()
            result[angle_key] = data

    # Preserve angle_1, angle_2, angle_3 ordering
    return {k: result[k] for k in sorted(result.keys())}
