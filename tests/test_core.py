"""Unit tests for core ResearchMind modules."""

from datetime import datetime, timedelta

from agent.decomposer import _fallback_decompose
from agent.scorer import score_sources
from agent.synthesizer import _extract_suggested_followups, _parse_sections
from memory.chat_memory import ResearchMemory
from output.pdf_generator import generate_pdf


def test_scorer_deduplicates_and_ranks():
    recent_date = (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%d")
    old_date = "2020-01-01"

    sources = [
        {
            "title": "ArXiv Paper",
            "url": "https://arxiv.org/abs/2501.00001",
            "content": "Paper content",
            "published_date": recent_date,
            "score": 0.92,
        },
        {
            "title": "ArXiv Paper Duplicate",
            "url": "https://www.arxiv.org/abs/2501.00001/",
            "content": "Duplicate content",
            "published_date": recent_date,
            "score": 0.70,
        },
        {
            "title": "Random Blog",
            "url": "https://randomblog.example.com/post",
            "content": "Blog content",
            "published_date": old_date,
            "score": 0.55,
        },
        {
            "title": "Low Quality Post",
            "url": "https://lowquality.example.com/spam",
            "content": "Spam content",
            "published_date": old_date,
            "score": 0.20,
        },
    ]

    ranked = score_sources(sources, top_k=5)
    assert len(ranked) == 2
    assert ranked[0]["domain"] == "arxiv.org"
    assert ranked[0]["credibility_score"] > ranked[1]["credibility_score"]
    assert ranked[0]["domain_score"] == 95
    assert ranked[0]["recency_score"] == 100


def test_memory_sliding_window_and_clear():
    mem = ResearchMemory(max_exchanges=2)
    mem.add_exchange("q1", "a1")
    mem.add_exchange("q2", "a2")
    mem.add_exchange("q3", "a3")

    history = mem.get_history()
    assert len(history) == 4
    assert history[0]["content"] == "q2"

    mem.store_research("q3", {"report": "a3"})
    assert mem.has_research() is True
    mem.clear()
    assert mem.has_research() is False
    assert mem.get_history() == []


def test_synthesizer_parsing_and_followups():
    sample_md = """## Executive Summary
Summary text.

## Key Findings
- Finding A

## Deep Analysis
Analysis body.

## Conflicting Viewpoints
Sources are broadly consistent on this topic.

## Knowledge Gaps
More longitudinal studies needed.

## Sources Used
**[Paper](https://arxiv.org)**

## Suggested Follow-ups
- What are the hardware costs?
- How does it compare to alternatives?
- What is the timeline for adoption?
"""
    cleaned, followups = _extract_suggested_followups(sample_md)
    assert "## Suggested Follow-ups" not in cleaned
    assert len(followups) == 3
    assert followups[0] == "What are the hardware costs?"

    sections = _parse_sections(cleaned)
    assert sections["executive_summary"] == "Summary text."
    assert "Finding A" in sections["key_findings"]
    assert "longitudinal" in sections["knowledge_gaps"]


def test_fallback_decompose_returns_three():
    qs = _fallback_decompose("Solid-state batteries")
    assert len(qs) == 3
    assert all("Solid-state batteries" in q for q in qs)


def test_pdf_generator_full_and_followup():
    full_pdf = generate_pdf({
        "query": "Quantum Error Correction",
        "report": "## Executive Summary\nTest summary.",
        "sections": {"executive_summary": "Test summary."},
        "sub_questions": ["Q1", "Q2", "Q3"],
        "sources": [{"title": "Nature", "url": "https://nature.com", "credibility_score": 95}],
        "is_followup": False,
    })
    assert full_pdf.startswith(b"%PDF")

    followup_pdf = generate_pdf({
        "query": "Tell me more",
        "report": "Focused follow-up answer.",
        "sections": {"answer": "Focused follow-up answer."},
        "sources": [],
        "is_followup": True,
    })
    assert followup_pdf.startswith(b"%PDF")
