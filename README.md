# ResearchMind

ResearchMind is a voice-enabled research assistant for web sources, academic papers, and uploaded PDFs. Ask a question by typing or speaking, inspect the passages behind the answer, and export the report as PDF or Markdown.

[Live demo](https://agarwallabulbul-researchmind.hf.space/) · [Hugging Face Space](https://huggingface.co/spaces/agarwallabulbul/ResearchMind) · [Evaluation results](evaluation/RESULTS.md)

## Research modes

| Mode | New question or fresh search | Follow-up |
| --- | --- | --- |
| **Web** | Decomposes the question into three search angles, runs Tavily searches in parallel, then deduplicates and ranks the results. | Retrieves matching passages from the current topic’s ChromaDB index, with the previous answer’s excerpts as a fallback. |
| **Papers** | Looks up academic abstracts in Crossref. For *Attention Is All You Need*, it uses the original NeurIPS proceedings record. | Reuses the current paper excerpts. A fresh-search request or a different paper title triggers a new lookup. |
| **My PDF** | Extracts text from an uploaded PDF and retrieves relevant passages with page numbers. | Searches the same document using semantic retrieval, with keyword matching as a fallback. |

Select **New topic** to switch modes. In **Web**, ask to “search again” to run Tavily again from the current mode. The Web mode also includes **Property Lens**, a form for researching a neighbourhood and reviewing the resulting evidence against a due diligence checklist.

## Architecture

```mermaid
flowchart TD
    Typed["Typed question"] --> UI["Browser and Streamlit interface"]
    Mic["Microphone via MediaRecorder"] --> Audio["Audio over /voice WebSocket"]
    Audio --> STT["Groq Whisper transcription"]
    STT --> UI
    UI --> Agent["Python research orchestrator"]

    Agent -->|New or fresh Web search| Web["Query decomposition, Tavily search, and ranking"]
    Agent -->|Web follow-up| Retrieve["Semantic passage retrieval"]
    Web -->|Index selected sources| Index[("Session ChromaDB index")]
    Index --> Retrieve
    Agent -->|Papers| Papers["Crossref lookup or current paper excerpts"]
    Agent -->|My PDF| PDF["pypdf extraction and page retrieval"]

    Web --> Evidence["Selected source excerpts"]
    Retrieve --> Evidence
    Papers --> Evidence
    PDF --> Evidence
    Evidence --> Generate["Groq GPT-OSS via LangChain"]
    Generate --> Citations["Citation ID and link validation"]
    Citations --> Reply["Written answer and source inspector"]
    Reply --> Export["PDF and Markdown exports"]
    Reply --> TTS["Optional browser speech synthesis"]
```

- **Application and transport** use Streamlit for the interface and Starlette for the same-origin `/voice` WebSocket.
- **Generation** uses GPT-OSS 120B through LangChain’s `ChatGroq`, with GPT-OSS 20B as a fallback. The selected excerpts appear in both the generation prompt and the source inspector.
- **Retrieval** uses ChromaDB with ONNX `all-MiniLM-L6-v2` embeddings. The in-memory collections are scoped to individual sessions.
- **Citation validation** maps inline references such as `[S1]` to the evidence supplied for that answer. It flags unknown references. Claim-level support still requires reading the cited passage.

## Voice and session handling

- **Dictate** transcribes a recording into the composer so you can edit it before sending.
- **Voice chat** submits the transcript and reads the answer summary aloud. Under **Settings → Assistant voice**, you can choose and preview the voices available in your browser.
- The browser streams recording chunks over the WebSocket on HTTPS or localhost. Groq Whisper Large V3 Turbo transcribes the recording after the turn ends. Each recording is capped at one minute and 4 MiB. When the app runs without the custom route, the browser sends the completed recording through Streamlit.
- Chat context, source excerpts, and the retrieval index live in the current session. Refreshing or selecting **New topic** starts a fresh conversation. Groq receives the completed audio for transcription and selected passages for answer generation.
- PDF uploads support unlocked, text-based documents up to 10 MB, 150 pages, and 600,000 extracted characters. Scans require OCR before upload.

## Run locally

Use Python 3.11 or later.

```bash
git clone https://github.com/bulbul-agarwalla/ResearchMind.git
cd ResearchMind
python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
```

Create a local `.env` file with the server credentials.

```dotenv
GROQ_API_KEY=your_groq_key
TAVILY_API_KEY=your_tavily_key
```

Groq powers generated answers and speech transcription. Tavily is required for Web searches. Papers and My PDF can show source previews when the Groq key is missing. Browser speech playback uses the device’s available voices.

```bash
python -m streamlit run server.py
```

Open [localhost:8501](http://localhost:8501/) and grant microphone permission when using voice input.

## Deployment

The live Hugging Face Space uses the repository’s Dockerfile and serves the app on port `7860`. When `main` is updated, GitHub Actions adds the Space configuration to the deploy copy of this README and uploads the release. The workflow reads `HF_TOKEN` from GitHub Actions secrets. The running Space reads `GROQ_API_KEY` and `TAVILY_API_KEY` from its Space secrets.

To run the same container locally with the `.env` file:

```bash
docker build -t researchmind .
docker run --rm -p 7860:7860 --env-file .env researchmind
```

## Tests and evaluation

```bash
python -m pip install pytest
python -m pytest -q
python -m evaluation.benchmark
python -m evaluation.benchmark --semantic
```

The tests cover research routing, citation mapping, PDF extraction and export, and voice transcription and transport. The benchmark compares PDF passage retrieval against labelled examples. The semantic run may download the MiniLM model on first use. Results, failure cases, and evaluation limits are documented in [evaluation/RESULTS.md](evaluation/RESULTS.md).

## Repository layout

| Path | Responsibility |
| --- | --- |
| [`app.py`](app.py) and [`server.py`](server.py) | Streamlit application and WebSocket entry point |
| [`agent/`](agent/) | Query routing, source ranking, answer generation, and citation validation |
| [`utils/`](utils/) and [`vector_store/`](vector_store/) | Search integrations, PDF passage retrieval, and session vector index |
| [`voice/`](voice/) and [`ui/`](ui/) | Voice recording, transcription, playback controls, and interface |
| [`output/`](output/) | PDF report rendering |
| [`tests/`](tests/) and [`evaluation/`](evaluation/) | Automated tests and retrieval benchmarks |
