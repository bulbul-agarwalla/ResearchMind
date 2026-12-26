# Retrieval and citation experiments

## What changed

ResearchMind originally had semantic retrieval for web results. For PDF questions I compared a simple page-order baseline, a keyword fallback and the existing MiniLM embedding model. The goal was to find the page that answers the question even when the reader uses different wording.

## Reproduce locally

Run from the project root after installing the dependencies.

```bash
python -m evaluation.benchmark
python -m evaluation.benchmark --semantic
```

Both use the same ten hand-labelled questions about an eight-page synthetic library study in [benchmark.py](benchmark.py). Each simulated page contains one sentence. Hit@k counts questions whose expected page appears in the first k results. The semantic run uses ChromaDB's ONNX all-MiniLM-L6-v2 model. Its first run may download model files.

| Method | Hit@1 | Hit@2 |
|---|---:|---:|
| Always take the first two pages | — | 2/10 |
| Distinct keywords with evenly spaced pages when nothing overlaps | 8/10 | 9/10 |
| ChromaDB semantic retrieval | 10/10 | 10/10 |

For “Who was missing on Saturdays and Sundays?” the expected page says “A limitation was the absence of weekend visitors.” No useful terms overlapped. The fallback sampled pages 1 and 8, missing page 7. The vector search returned page 7 first. Conversely, the keyword method got credit for the final question simply because the final page happened to be in the sample.

Use semantic retrieval by default and keep the text fallback for environments where indexing fails. This is a small regression fixture. Long papers, scanned pages, tables, specialist notation and multilingual questions need separate testing. These results do not estimate real-world accuracy.

## Citation checks

Eight out of eight deterministic mapping cases passed. Tests cover duplicate references, out-of-range IDs, missing citations and matching or unknown URLs. The check can detect a reference outside the provided source list. It cannot tell whether a real passage supports a particular claim. Open **Read passage** to review the evidence.

## Voice and session controls

A browser test with a simulated microphone and stubbed provider responses exposed a cancellation race. A microphone request could resolve after the user cancelled and started a new recording. Each recording now has a generation number. Late requests stop their own tracks immediately. Retesting confirmed that cancellation and New Topic released all simulated tracks. The browser test also exercised edited dictation, a spoken follow-up and a sample PDF. The Crossref example used a live search. A later live browser check streamed a synthetic recording of “How do solar panels convert light to electricity?” through the WebSocket. Groq Whisper transcribed the question correctly. Tavily returned 12 candidates and Groq generated a report using GPT-OSS 120B. The app queued the spoken reply. A single synthetic recording cannot establish real-world recognition accuracy. Physical microphone quality and audible playback on a user device remain untested.

The live report exposed a citation formatting mismatch. GPT-OSS used lenticular brackets such as 【S1】, which the original parser missed. The parser now normalizes those IDs and grouped references. A live synthetic PDF test confirmed one mapped source, and both report downloads succeeded. The model also supplied explanatory background beyond the PDF excerpt. Citation mapping alone does not check that extra explanation.

## Session isolation

In a browser test with simulated speech and model responses, a spoken follow-up included the edited first question in the model prompt. A second tab in the same browser profile started empty while the first still displayed both turns. PDF and Markdown downloads worked. **New topic** cleared the conversation and stopped the microphone. Refreshing after another completed turn opened an empty chat. A separate test against the local app confirmed that refreshing cleared an uploaded PDF.

## Optional generation check

```bash
python -m evaluation.benchmark --semantic --live
```

This sends the ten synthetic questions and retrieved excerpts to Groq using `GROQ_API_KEY` from the environment or local `.env`. It may consume API credits. The script reports expected phrase presence, expected page citations and median generation latency. Paraphrases can fail a phrase check even when correct. Review answers before drawing conclusions. No live model results are reported here.
