"""
Query Decomposer — Breaks a user query into 3 focused sub-questions
using Groq LLM for multi-angle research coverage.
"""

import json
import re
from typing import Optional

from agent.llm import MissingAPIKeyError, invoke_groq


DECOMPOSE_PROMPT = """You are a research query decomposer. Given a user's research query, break it down into exactly 3 focused sub-questions that together cover the topic comprehensively from different angles.

Rules:
- Return ONLY a JSON array of 3 strings
- Each sub-question should explore a different angle (e.g., current state/mechanisms, real-world impact/evidence, challenges/future outlook)
- Sub-questions should be specific and searchable
- Do NOT include any explanation, markdown, or extra text

Example input: "Impact of AI on healthcare"
Example output: ["What are the current applications of AI in medical diagnosis and treatment?", "How is AI improving healthcare efficiency and reducing costs?", "What are the ethical concerns and regulatory challenges of AI in healthcare?"]

User query: {query}"""


def decompose_query(query: str, api_key: Optional[str] = None) -> list[str]:
    """
    Break a research query into 3 focused sub-questions.
    Falls back to structured template sub-questions if parsing fails.
    """
    try:
        raw, _ = invoke_groq(
            messages=[
                {
                    "role": "system",
                    "content": "You are a precise JSON-only responder. Return only valid JSON arrays.",
                },
                {"role": "user", "content": DECOMPOSE_PROMPT.format(query=query)},
            ],
            temperature=0.3,
            max_tokens=512,
            api_key=api_key,
        )

        # Direct JSON parse
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list) and len(parsed) >= 3:
                return [str(q).strip() for q in parsed[:3]]
        except json.JSONDecodeError:
            pass

        # Regex fallback for fenced or prose-wrapped JSON
        json_match = re.search(r"\[.*?\]", raw, re.DOTALL)
        if json_match:
            try:
                parsed = json.loads(json_match.group())
                if isinstance(parsed, list) and len(parsed) >= 3:
                    return [str(q).strip() for q in parsed[:3]]
            except json.JSONDecodeError:
                pass

        return _fallback_decompose(query)

    except MissingAPIKeyError:
        raise
    except Exception as exc:
        print(f"[Decomposer] Error during decomposition: {type(exc).__name__}")
        return _fallback_decompose(query)


def _fallback_decompose(query: str) -> list[str]:
    """Generate 3 structured sub-questions when LLM parsing fails."""
    return [
        f"What is the current state and latest developments in {query}?",
        f"What are the key challenges, limitations, and debates around {query}?",
        f"What are the future trends and real-world impact of {query}?",
    ]
