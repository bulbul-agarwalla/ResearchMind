"""
ResearchAgent (brain.py) — Main orchestrator that classifies queries,
runs multi-angle research or RAG follow-up answers, and emits live pipeline events.
"""

import re
import time
from typing import Callable, Optional

from agent.decomposer import decompose_query
from agent.llm import MissingAPIKeyError, invoke_groq
from agent.scorer import score_sources
from agent.synthesizer import synthesize
from agent.evidence import safe_url
from utils.papers import find_papers, select_passages
from memory.chat_memory import ResearchMemory
from utils.search import multi_search
from vector_store.store import VectorStore

CLASSIFY_PROMPT = """You are a query classifier. Given a user message and their conversation history, decide if this is:
- "new_research": A brand-new research topic requiring web search
- "followup": A follow-up question about something already researched

Rules:
- If there is no conversation history, it is ALWAYS "new_research"
- If the message asks to go deeper, explain more, or asks about a sub-topic of recent research, it is "followup"
- If the message introduces a completely different topic, it is "new_research"
- If the user supplies a paper title to look up or asks for another paper, it is "new_research"
- Return ONLY the string "new_research" or "followup" with no other text

Conversation history summary:
{history_summary}

Current message:
{message}"""

FRESH_SEARCH = re.compile(
    r"\b(?:search|look up|find)\b.*\b(?:fresh|again|direct\w*|from scratch|new sources?)\b"
    r"|\b(?:fresh|new) search\b"
    r"|\b(?:not|without|ignore)\b.*\b(?:prev\w*|earlier|old|existing)\b.*\b(?:context|contect|sources?|results?)\b",
    re.I,
)

DEPTH_CONFIG = {
    "quick": {"max_per_angle": 2, "top_k": 4},
    "standard": {"max_per_angle": 4, "top_k": 5},
    "deep": {"max_per_angle": 6, "top_k": 8},
}


class ResearchAgent:
    """
    Main orchestrator for ResearchMind.
    Handles query classification, parallel multi-angle research, and RAG follow-up answering.
    """

    def _classify(
        self,
        query: str,
        memory: ResearchMemory,
        groq_api_key: Optional[str] = None,
    ) -> str:
        """Classify query as 'new_research' or 'followup'."""
        if not memory.has_research() or FRESH_SEARCH.search(query):
            return "new_research"

        history_summary = memory.get_research_context()
        try:
            raw, _ = invoke_groq(
                messages=[
                    {
                        "role": "user",
                        "content": CLASSIFY_PROMPT.format(
                            history_summary=history_summary,
                            message=query,
                        ),
                    }
                ],
                temperature=0.1,
                max_tokens=32,
                api_key=groq_api_key,
            )
            if "followup" in raw.lower():
                return "followup"
            return "new_research"
        except MissingAPIKeyError:
            raise
        except Exception as exc:
            print(f"[Brain] Classification error: {type(exc).__name__}")
            return "new_research"

    def _paper_query(self, query, memory, fresh, api_key):
        # Only user questions may clarify a fresh search. Old excerpts and model
        # answers cannot steer the new lookup.
        earlier = [m["content"] for m in memory.get_history() if m["role"] == "user"][-3:] if fresh else []
        try:
            text, _ = invoke_groq(
                messages=[
                    {"role": "system", "content": (
                        "Write one concise bibliographic search query. Fix typos and disambiguate "
                        "the research field. If asked for a landmark paper and you know its title "
                        "and author, use them as search terms. Preserve an explicit paper title. "
                        "Earlier user questions are only for resolving references like 'it'. "
                        "Return only search terms, no explanation."
                    )},
                    {"role": "user", "content": f"Earlier questions: {earlier}\nRequest: {query}"},
                ],
                temperature=0.1,
                max_tokens=96,
                api_key=api_key,
            )
            return text.strip().strip('"')[:350] or query
        except Exception:
            prior = memory.get_last_report()
            return prior.get("search_query", prior["query"]) if fresh and prior else query

    def run(
        self,
        query: str,
        memory: ResearchMemory,
        vector_store: VectorStore,
        depth: str = "standard",
        groq_api_key: Optional[str] = None,
        tavily_api_key: Optional[str] = None,
        on_step: Optional[Callable[[str, dict], None]] = None,
        mode: str = "Web",
        paper: Optional[dict] = None,
        level: str = "Standard",
    ) -> dict:
        start = time.monotonic()
        emit = on_step or (lambda _stage, _data: None)
        cfg = DEPTH_CONFIG.get(depth, DEPTH_CONFIG["standard"])
        previous = memory.get_last_report()
        details = {}
        try:
            query = query.strip()
            if not query or len(query) > 4000:
                raise ValueError("Ask a question of up to 4,000 characters.")
            if previous and previous["mode"] != mode:
                raise ValueError("Choose New Topic to change the source.")
            if mode == "My PDF":
                if not paper:
                    raise ValueError("Choose a PDF before asking your question.")
                followup = bool(previous)
                terms = f"{previous['query']} {query}" if previous and len(query.split()) < 6 else query
                emit("paper", {"label": "Searching PDF pages"})
                sources = select_passages(paper, terms, cfg["top_k"], vector_store)
                emit("paper", {"label": f"Selected {len(sources)} PDF passages"})
            elif mode == "Papers":
                fresh = bool(FRESH_SEARCH.search(query))
                try:
                    followup = self._classify(query, memory, groq_api_key) == "followup"
                except MissingAPIKeyError:
                    followup = False
                if followup:
                    sources = previous["sources"]
                    details["search_query"] = previous.get("search_query", previous["query"])
                else:
                    search_query = self._paper_query(query, memory, fresh, groq_api_key)
                    details["search_query"] = search_query
                    emit("paper", {"label": "Looking up papers"})
                    sources = find_papers(search_query, cfg["top_k"])
                if not sources:
                    raise ValueError("No abstracts found. Try a narrower topic or upload a PDF.")
                emit("paper", {"label": f"Using {len(sources)} paper sources"})
            elif mode == "Web":
                emit("classify", {"status": "running"})
                classification = self._classify(query, memory, groq_api_key)
                followup = classification == "followup"
                emit("classify", {"status": "done", "mode": classification})
                if followup:
                    sources = self._retrieve(query, vector_store, previous, emit)
                else:
                    sources, details = self._web(query, cfg, groq_api_key, tavily_api_key, emit)
            else:
                raise ValueError("Choose Web, Papers or My PDF.")

            # Keep the same excerpts in the prompt and the on-screen evidence panel.
            budget = min(2000, 8000 // max(len(sources), 1))
            evidence = [dict(src, content=src["content"][:budget]) for src in sources]
            emit("synthesize", {"status": "running"})
            try:
                answer = synthesize(
                    query,
                    evidence,
                    memory.get_history() if followup else [],
                    groq_api_key,
                    details.get("sub_questions"),
                    level,
                )
            except MissingAPIKeyError:
                if mode == "Web" or not evidence:
                    raise
                # Keep the actual retrieved material useful even before BYOK setup.
                quote = evidence[0]["content"][:450].strip()
                if len(evidence[0]["content"]) > len(quote):
                    quote = quote.rsplit(" ", 1)[0] + "…"
                answer = {
                    "report": f"Source preview [S1]\n\n{quote}",
                    "sections": {"answer": quote},
                    "preview": True,
                    "checks": {"cited": [1], "unresolved": 0, "available": len(evidence)},
                    "model_used": "Source preview",
                }
            emit("synthesize", {"status": "done", "model_used": answer["model_used"]})
            if previous and not followup:
                memory.clear()
                if mode == "Web":
                    vector_store.reset()
            if mode == "Web" and not followup:
                emit("embed", {"status": "running"})
                try:
                    count = vector_store.embed_sources(
                        [dict(s, content=s["content"][:24000]) for s in sources]
                    )
                except Exception:
                    count = 0
                details["chunks_indexed"] = count
                emit("embed", {"status": "done", "chunks_indexed": count})

            result = {
                **details,
                **answer,
                "sources": evidence,
                "query": query,
                "is_followup": followup,
                "mode": mode,
                "level": level,
                "elapsed_sec": round(time.monotonic() - start, 2),
                "error": None,
            }
            memory.store_research(query, result)
            memory.add_exchange(query, result["report"])
            return result
        except (ValueError, MissingAPIKeyError) as exc:
            error = str(exc)
        except Exception as exc:
            error = (
                "Answer generation is unavailable. Please try again later."
                if "Invalid GROQ_API_KEY" in str(exc)
                else "Research could not finish. Please try again later."
            )
        # A failed first turn leaves the source selector unlocked. Discard any partial PDF index.
        if not previous and mode == "My PDF":
            vector_store.reset()
        return {
            "query": query,
            "report": error,
            "error": error,
            "sources": [],
            "elapsed_sec": round(time.monotonic() - start, 2),
        }

    def _web(self, query, cfg, groq_key, tavily_key, emit):
        emit("decompose", {"status": "running"})
        questions = decompose_query(query, api_key=groq_key)
        emit("decompose", {"status": "done", "sub_questions": questions})
        emit("search", {"status": "running"})
        results = multi_search(questions, max_results=cfg["max_per_angle"], api_key=tavily_key)
        raw = [src for angle in results.values() for src in angle.get("sources", [])]
        emit("search", {"status": "done", "raw_count": len(raw)})
        usable = [s for s in raw if (s.get("content") or "").strip() and safe_url(s.get("url", ""))]
        if not usable:
            raise ValueError("No usable web evidence found. Try another query or use Papers.")
        emit("score", {"status": "running"})
        sources = score_sources(usable, top_k=cfg["top_k"])
        emit("score", {"status": "done", "top_count": len(sources)})
        return sources, {
            "raw_source_count": len(raw),
            "sub_questions": questions,
            "scores": [s["credibility_score"] for s in sources],
        }

    def _retrieve(self, query, vector_store, previous, emit):
        emit("retrieve", {"status": "running"})
        chunks = (
            vector_store.semantic_search(query, k=5)
            if vector_store.get_stats()["embedded_chunks"]
            else []
        )
        emit("retrieve", {"status": "done", "chunks_found": len(chunks)})
        if not chunks:
            emit("paper", {"label": "Using excerpts from this chat"})
            return previous["sources"] if previous else []
        by_url = {}
        for chunk in chunks:
            url = chunk["source"]
            if url not in by_url:
                by_url[url] = {
                    "url": url,
                    "title": chunk["title"],
                    "angle": "Retrieved passage",
                    "credibility_score": chunk.get("credibility_score"),
                    "content": "",
                }
            by_url[url]["content"] += chunk["text"] + "\n"
        return list(by_url.values())
