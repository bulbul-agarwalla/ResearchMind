"""Integration checks for research routing, evidence, and session isolation."""

from io import BytesIO
from unittest.mock import Mock

from fpdf import FPDF
import pytest
from pypdf import PdfReader

from agent.brain import ResearchAgent
from agent.evidence import check_references
from evaluation.benchmark import evaluate
from memory.chat_memory import ResearchMemory
from output.pdf_generator import generate_pdf
from utils.papers import find_papers, read_paper, select_passages


def test_academic_search_normalizes_and_ranks(monkeypatch):
    item = {
        "title": ["A"],
        "abstract": "<p>Evidence &amp; context</p>",
        "DOI": "10.123/ABC",
        "issued": {"date-parts": [[2018]]},
        "author": [{"family": "Lee"}],
    }
    second = {**item, "DOI": "10.123/b", "is-referenced-by-count": 300}
    response = Mock()
    response.json.return_value = {"message": {"items": [item, second, item, {}]}}
    monkeypatch.setattr("utils.papers.httpx.get", lambda *a, **kw: response)
    papers = find_papers("test topic", 5)
    assert len(papers) == 2
    assert papers[0]["citations"] == 300
    assert papers[1]["url"] == "https://doi.org/10.123/abc"
    assert papers[1]["content"] == "Evidence & context"
    assert papers[1]["authors"] == "Lee"


@pytest.fixture
def paper():
    pdf = FPDF()
    pdf.set_font("Helvetica", size=10)
    for line in ["Introduction", "The trial involved 48 volunteers.", "Conclusions"]:
        pdf.add_page()
        pdf.cell(text=line)
    return read_paper(bytes(pdf.output()), "sample.pdf")


def test_pdf_passage_and_export(paper):
    selected = select_passages(paper, "How many volunteers?", 1)
    assert selected[0]["page"] == 2
    result = generate_pdf({"query": "Volunteers?", "report": "48 [S1].", "sources": selected})
    text = PdfReader(BytesIO(result)).pages[0].extract_text()
    assert "sample.pdf" in text and "p. 2" in text and "[S1]" in text


def test_unreadable_pdf():
    with pytest.raises(ValueError):
        read_paper(b"not pdf", "file.pdf")
    pdf = FPDF()
    pdf.add_page()
    with pytest.raises(ValueError, match="No text"):
        read_paper(bytes(pdf.output()), "blank.pdf")


def test_answer_uses_exact_displayed_evidence(monkeypatch, paper):
    agent, memory = ResearchAgent(), ResearchMemory()
    llm = Mock(return_value=("48 volunteers [S1]. Another claim [S9].", "fake"))
    monkeypatch.setattr("agent.synthesizer.invoke_groq", llm)
    result = agent.run(
        "How many volunteers?", memory, Mock(), mode="My PDF", paper=paper, level="Simple"
    )
    assert result["sources"][0]["page"] == 2
    assert result["checks"] == {"available": 3, "cited": [1], "unresolved": 1}
    assert "[S9]" not in result["report"]
    system, prompt = llm.call_args.kwargs["messages"]
    assert "beginner" in system["content"]
    assert all(src["content"] in prompt["content"] for src in result["sources"])
    assert memory.total_queries() == 1


def test_no_evidence_skips_generation(monkeypatch):
    monkeypatch.setattr("agent.brain.decompose_query", lambda *a, **kw: ["A"])
    monkeypatch.setattr("agent.brain.multi_search", lambda *a, **kw: {})
    llm = Mock()
    monkeypatch.setattr("agent.synthesizer.invoke_groq", llm)
    memory = ResearchMemory()
    result = ResearchAgent().run("Anything?", memory, Mock())
    assert "No usable web evidence" in result["error"]
    assert not memory.has_research()
    llm.assert_not_called()


def test_followup_keeps_papers_and_context(monkeypatch):
    agent, memory = ResearchAgent(), ResearchMemory()
    monkeypatch.setattr("agent.brain.invoke_groq", Mock(side_effect=[
        ("Original topic", "fake"), ("followup", "fake"),
    ]))
    find = Mock(
        return_value=[{"title": "Test", "url": "https://example.org", "content": "The evidence"}]
    )
    monkeypatch.setattr("agent.brain.find_papers", find)
    llm = Mock(return_value=("Paper [S1]", "fake"))
    monkeypatch.setattr("agent.synthesizer.invoke_groq", llm)
    agent.run("Original topic", memory, Mock(), mode="Papers")
    followup = agent.run("How?", memory, Mock(), mode="Papers")
    assert followup["is_followup"] and "Original topic" in llm.call_args.kwargs["messages"][1]["content"]
    find.assert_called_once()
    assert ResearchAgent().run("Web?", memory, Mock(), mode="Web")["error"]


def test_separate_sessions_and_clear_start_with_fresh_papers(monkeypatch):
    agent, first, second = ResearchAgent(), ResearchMemory(), ResearchMemory()
    monkeypatch.setattr(ResearchAgent, "_paper_query", lambda self, query, *_: query)
    find = Mock(side_effect=lambda query, count: [
        {"title": query, "url": "https://example.org", "content": f"Excerpt on {query}"}
    ])
    monkeypatch.setattr("agent.brain.find_papers", find)
    llm = Mock(return_value=("Answer [S1]", "fake"))
    monkeypatch.setattr("agent.synthesizer.invoke_groq", llm)
    agent.run("Original topic", first, Mock(), mode="Papers")
    for current in (second, first):
        if current is first:
            assert first.has_research()
            first.clear()
        result = agent.run("Different topic", current, Mock(), mode="Papers")
        assert not result["is_followup"]
        assert "Original topic" not in llm.call_args.kwargs["messages"][1]["content"]
        assert current.total_queries() == 1
    assert find.call_count == 3


def test_new_web_topic_replaces_previous_context(monkeypatch):
    agent, memory, store = ResearchAgent(), ResearchMemory(), Mock()
    monkeypatch.setattr("agent.brain.invoke_groq", lambda **kw: ("new_research", "fake"))
    monkeypatch.setattr(agent, "_web", lambda query, *args: (
        [{"title": query, "url": "https://example.org", "content": query}], {}
    ))
    llm = Mock(return_value=("Answer [S1]", "fake"))
    monkeypatch.setattr("agent.synthesizer.invoke_groq", llm)
    agent.run("Original topic", memory, store)
    result = agent.run("Different topic", memory, store)
    assert not result["is_followup"]
    assert "Original topic" not in llm.call_args.kwargs["messages"][1]["content"]
    assert "Original topic" not in memory.get_research_context()
    assert memory.get_history()[0]["content"] == "Different topic"
    store.reset.assert_called_once()


def test_unmatched_links_and_citation_numbers():
    report, checks = check_references(
        "Finding [Source 1]. [Link](https://wrong.org) [S22]\n## Sources Used\n[S1]",
        [{"url": "https://right.org"}],
    )
    assert checks["unresolved"] == 2 and checks["cited"] == [1]
    assert "wrong.org" not in report and "Sources Used" not in report


def test_offline_benchmark():
    first, second, checks = evaluate()
    assert first >= 8 and second >= 9 and checks == 8


def test_no_key_yields_labelled_evidence_not_generated_text(paper, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    store = Mock()
    store.get_stats.return_value = {"embedded_chunks": 0}
    store.semantic_search.return_value = []
    result = ResearchAgent().run("volunteers", ResearchMemory(), store, mode="My PDF", paper=paper)
    assert result["preview"] and result["report"].startswith("Source preview")
    assert result["sources"][0]["page"] == 2


def test_first_turn_with_paper_index_and_followup(monkeypatch, paper):
    store = Mock()
    store.get_stats.side_effect = [{"embedded_chunks": 0}, {"embedded_chunks": 3}]
    store.semantic_search.return_value = [{"page": 2, "title": "trial p.2", "text": "48 volunteers"}]
    monkeypatch.setattr("agent.synthesizer.invoke_groq", lambda **kw: ("48 [S1]", "fake"))
    agent, memory = ResearchAgent(), ResearchMemory()
    for q in ["Study size?", "Who participated?"]:
        result = agent.run(q, memory, store, mode="My PDF", paper=paper)
        assert result["sources"][0]["page"] == 2
        assert result["sources"][0]["angle"] == "PDF excerpt"
    store.embed_sources.assert_called_once()
    assert store.semantic_search.call_count == 2


def test_web_report_and_retrieval_use_matching_ids(monkeypatch):
    monkeypatch.setattr("agent.brain.decompose_query", lambda *a, **kw: ["A"])
    url = "https://example.org/a"
    item = {"url": url, "title": "Test", "score": 1, "content": "A" * 27000}
    monkeypatch.setattr("agent.brain.multi_search", lambda *a, **kw: {"angle_1": {"sources": [item]}})
    monkeypatch.setattr("agent.brain.invoke_groq", lambda **kw: ("followup", "fake"))
    llm = Mock(side_effect=[("## Executive Summary\nSummary [S1]", "fake"), ("Reply [S1]", "fake")])
    monkeypatch.setattr("agent.synthesizer.invoke_groq", llm)
    store = Mock()
    store.embed_sources.return_value = 3
    store.get_stats.return_value = {"embedded_chunks": 3}
    store.semantic_search.return_value = [
        {"title": "Test", "source": url, "text": "Chunk 1"},
        {"title": "Test", "source": url, "text": "Chunk 2"},
    ]
    agent, memory = ResearchAgent(), ResearchMemory()
    first = agent.run("Start", memory, store)
    assert first["sections"]["executive_summary"] == "Summary [S1]"
    assert len(first["sources"][0]["content"]) == 2000
    assert len(store.embed_sources.call_args.args[0][0]["content"]) == 24000
    second = agent.run("Continue", memory, store)
    assert second["is_followup"] and len(second["sources"]) == 1
    assert "Chunk 2" in second["sources"][0]["content"]


def test_gpt_oss_citation_brackets():
    text, checks = check_references("A【S1】. B ［S2］. C【S1, S2】. D【S9】.", [{}, {}])
    assert text == "A[S1]. B [S2]. C[S1] [S2]. D(unmatched reference)."
    assert checks == {"cited": [1, 2], "unresolved": 1, "available": 2}


def test_fresh_paper_search_replaces_previous_sources(monkeypatch):
    agent, memory = ResearchAgent(), ResearchMemory()
    power = {"title": "Power transformers", "url": "https://example.org", "content": "Old evidence"}
    memory.store_research("famous tranformer paper in ia", {"mode": "Papers", "sources": [power],
                                                          "query": "famous tranformer paper in ia"})
    memory.add_exchange("famous tranformer paper in ia", "Old answer")
    rewrite = Mock(return_value=("Attention Is All You Need Vaswani", "fake"))
    llm = Mock(return_value=("Vaswani et al. introduced the Transformer [S1].", "fake"))
    monkeypatch.setattr("agent.brain.invoke_groq", rewrite)
    monkeypatch.setattr("agent.synthesizer.invoke_groq", llm)
    result = agent.run("can you sercah it from dircet availble not from the prev contect",
                       memory, Mock(), mode="Papers")
    assert result["error"] is None and not result["is_followup"]
    source, = result["sources"]
    assert source["title"] == "Attention Is All You Need"
    assert source["url"].startswith("https://proceedings.neurips.cc/")
    assert result["checks"]["cited"] == [1]
    assert "Old evidence" not in llm.call_args.kwargs["messages"][1]["content"]
    assert "Old answer" not in rewrite.call_args.kwargs["messages"][1]["content"]
    assert memory.total_queries() == 1
