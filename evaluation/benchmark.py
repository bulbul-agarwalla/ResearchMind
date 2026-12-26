"""Offline, hand-labelled regression checks for PDF retrieval and citation mapping.

Run with python -m evaluation.benchmark from the repository root.
The optional --live pass sends only these synthetic passages to Groq.
"""

import argparse
from statistics import median
from time import perf_counter

from agent.evidence import check_references
from agent.synthesizer import synthesize
from utils.papers import select_passages

PAPER = {
    "name": "Illustrative library study",
    "pages": [
        "We studied reading in a public library over twelve weeks.",
        "Recruitment posters attracted 48 volunteers.",
        "The control group used printed books.",
        "The second group used tablets at a fixed brightness.",
        "We recorded reading speed in words per minute.",
        "Median quiz scores increased by three points.",
        "A limitation was the absence of weekend visitors.",
        "Future research should include evening sessions.",
    ],
}
QUESTIONS = [
    ("How many weeks did the study cover?", 1, "twelve"),
    ("How many volunteers participated?", 2, "48"),
    ("What did the control group use?", 3, "printed"),
    ("Which device was set to a fixed brightness?", 4, "tablet"),
    ("How did they measure reading speed?", 5, "words per minute"),
    ("By how much did median quiz scores increase?", 6, "three"),
    ("What was a limitation?", 7, "weekend"),
    ("What should future research include?", 8, "evening"),
    ("Who was missing on Saturdays and Sundays?", 7, "weekend"),
    ("Describe plans for later work.", 8, "evening"),
]
REFERENCES = [
    ("Result [S1].", [1], 0),
    ("Result [S2] [S1].", [1, 2], 0),
    ("Result [S1] [S1].", [1], 0),
    ("Result [S0].", [], 1),
    ("Result [Source 3].", [], 1),
    ("See https://example.org/one.", [1], 0),
    ("See https://example.org/other.", [], 1),
    ("No citation.", [], 0),
]


def evaluate(live=False, store=None):
    first_two = top_two = top_one = matches = cited = 0
    times = []
    for question, expected, term in QUESTIONS:
        evidence = select_passages(PAPER, question, 2, store)
        pages = [row["page"] for row in evidence]
        first_two += expected <= 2
        top_two += expected in pages
        top_one += expected == pages[0]
        if expected not in pages:
            print(f"Miss: {question} (wanted p. {expected}, got {pages})")
        if live:
            start = perf_counter()
            answer = synthesize(question, evidence, [])
            times.append(perf_counter() - start)
            matches += term in answer["report"].lower()
            cited += any(pages[i - 1] == expected for i in answer["checks"]["cited"])

    sources = [{"url": "https://example.org/one"}, {"url": "https://example.org/two"}]
    passed = 0
    for report, expected, issues in REFERENCES:
        _, checks = check_references(report, sources)
        passed += checks["cited"] == expected and checks["unresolved"] == issues
    n = len(QUESTIONS)
    print(f"First two pages: {first_two}/{n} | Retrieval hit@1: {top_one}/{n} | hit@2: {top_two}/{n}")
    print(f"Citation mapping checks: {passed}/{len(REFERENCES)}")
    if live:
        print(f"Expected phrase present: {matches}/{n} | Expected page cited: {cited}/{n}")
        print(f"Median generation latency: {median(times):.2f}s")
    return top_one, top_two, passed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live", action="store_true", help="Run ten Groq calls using the synthetic data"
    )
    parser.add_argument(
        "--semantic", action="store_true", help="Use ChromaDB and its local MiniLM model"
    )
    args = parser.parse_args()
    if args.semantic:
        from vector_store.store import VectorStore

        index = VectorStore()
        try:
            evaluate(args.live, index)
            if index.get_stats()["embedded_chunks"] == 0:
                raise SystemExit("No semantic index. The printed results used the text fallback.")
        finally:
            index.reset()
    else:
        evaluate(args.live)
