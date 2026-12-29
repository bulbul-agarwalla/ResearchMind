# ResearchMind

ResearchMind is a voice-enabled research assistant for the web, academic papers, and PDFs. It pairs each answer with the excerpts used to generate it, so readers can inspect the evidence, ask follow-up questions, and export the report.

[Open the live demo](https://agarwallabulbul-researchmind.hf.space/) · [Read the evaluation](evaluation/RESULTS.md)

## Research workflow

| Mode | How it finds evidence | How follow-ups work |
| --- | --- | --- |
| **Web** | Runs three parallel Tavily searches, deduplicates results, and ranks sources by relevance, recency, and domain. | Retrieves passages from the current topic with ChromaDB. An explicit request to search again runs a new Tavily search. |
| **Papers** | Looks up academic abstracts in Crossref. A verified NeurIPS record is used for the original Transformer paper. | Uses the current papers for questions about their content. A new title or a request to search again starts a fresh lookup. |
| **My PDF** | Extracts text with pypdf and returns passages with page numbers. | Searches the uploaded document with semantic retrieval and falls back to keywords when the index is unavailable. |

Type a question, use **Dictate** to review a transcript before sending, or use **Voice chat** to ask aloud and hear the reply. The source inspector shows the excerpts behind references such as `[S1]`. The app checks whether each reference maps to a supplied source. Readers can open the passage to assess whether it supports the claim. Reports export as PDF or Markdown.

## Architecture

```mermaid
flowchart TD
    A["Typed question"] --> D["Research agent"]
    B["Recorded question"] --> C["Starlette WebSocket and Groq Whisper"]
    C --> D
    D -->|Web search| E["Tavily search and source ranking"]
    E -->|Index ranked passages| F[("Session ChromaDB")]
    D -->|Web follow-up| G["Semantic retrieval"]
    F --> G
    D -->|Papers| H["Crossref and current paper excerpts"]
    D -->|My PDF| I["PDF extraction and page retrieval"]
    E --> J["Selected source excerpts"]
    G --> J
    H --> J
    I --> J
    J --> K["GPT-OSS via LangChain and Groq"]
    K --> L["Citation validation"]
    L --> M["Streamlit answer and source inspector"]
    M --> N["PDF and Markdown export"]
    M --> O["Optional browser speech playback"]
```

- **Generation** uses GPT-OSS 120B, with GPT-OSS 20B as a fallback. The model receives the same source excerpts shown in the interface.
- **Retrieval** uses ChromaDB with ONNX `all-MiniLM-L6-v2` embeddings. The app keeps the index, messages, and source excerpts in memory for the current session. Select **New topic** or refresh the page to start fresh.
- **Voice** streams microphone chunks over a same-origin WebSocket on HTTPS or localhost. Whisper Large V3 Turbo transcribes the completed recording. Browser speech synthesis reads replies using the selected voice.
- **PDF input** supports unlocked, text-based files up to 10 MB and 150 pages, with a limit of 600,000 extracted characters. Scanned documents require OCR before upload.

## Run locally

Use Python 3.11 or later.

```bash
git clone https://github.com/bulbul-agarwalla/ResearchMind.git
cd ResearchMind
python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
```

Create a local `.env` file with `GROQ_API_KEY` for generation and transcription and `TAVILY_API_KEY` for web search. Keep this file outside version control.

```bash
python -m streamlit run server.py
```

Open [localhost:8501](http://localhost:8501/).

## Evaluation

On a ten-question synthetic PDF fixture, semantic retrieval returned the labelled page first for **10 of 10 questions**, compared with **8 of 10** for keyword retrieval. The fixture measures passage retrieval. Answer accuracy and whether each citation supports its claim require separate evaluation. See the [results and failure cases](evaluation/RESULTS.md).

```bash
python -m pip install pytest
python -m pytest -q
python -m evaluation.benchmark
python -m evaluation.benchmark --semantic
```

The first semantic run may download the MiniLM embedding model.

## Deployment

A GitHub Actions workflow publishes updates from `main` to the [Docker-based Hugging Face Space](https://huggingface.co/spaces/agarwallabulbul/ResearchMind). It uses the repository’s `HF_TOKEN` secret. Set `GROQ_API_KEY` and `TAVILY_API_KEY` in the Space settings.

```bash
docker build -t researchmind .
docker run --rm -p 7860:7860 --env-file .env researchmind
```

## Code map

| Location | Responsibility |
| --- | --- |
| [`app.py`](app.py) and [`server.py`](server.py) | Streamlit interface and WebSocket entry point |
| [`agent/`](agent/) | Research routing, ranking, generation, and citation checks |
| [`utils/`](utils/) and [`vector_store/`](vector_store/) | Search integrations, PDF retrieval, and the session index |
| [`voice/`](voice/) | Recording controls, transcription, and playback |
| [`tests/`](tests/) and [`evaluation/`](evaluation/) | Regression tests, benchmarks, and results |
