---
title: ResearchMind
emoji: 🤖
colorFrom: blue
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
---

<div align="center">
  <h1>🔬 ResearchMind</h1>
  <p><strong>Voice-enabled research assistant for the web, academic papers and PDFs</strong></p>

  [![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
  [![Powered by Groq](https://img.shields.io/badge/Powered%20by-Groq-f59e0b?logo=groq&logoColor=white)](https://groq.com/)
  [![ChromaDB](https://img.shields.io/badge/Vector%20DB-ChromaDB-purple.svg)](https://www.trychroma.com/)
  [![Streamlit](https://img.shields.io/badge/UI-Streamlit-ff4b4b.svg)](https://streamlit.io/)
</div>

---

![ResearchMind desktop interface](docs/researchmind-desktop.png)

[Mobile preview](docs/researchmind-mobile.png)

## ⚡ Overview

Ask a question by typing or speaking. ResearchMind keeps the written response on screen and lets you listen to a summary, inspect source passages and download PDF or Markdown reports. Under **Settings**, choose **Simple**, **Standard** or **Technical** for the next explanation. The animated particle globe responds to pointer movement and respects reduced-motion preferences.

| Source | What the answer uses | Keys |
|---|---|---|
| Web | Three parallel Tavily searches, source ranking and ChromaDB follow-ups | Groq and Tavily |
| Papers | Crossref abstracts with DOI links, year, authors and citation counts | Groq for explanations |
| My PDF | Page-numbered passages from a text PDF, retrieved using MiniLM or keyword search | Groq for explanations |

Without a Groq key, Papers and My PDF show a labelled source preview. Try typing **solar panel efficiency** in Papers. For a new paper search or to switch source, select **New Topic**. Follow-ups in Papers use the same abstract excerpts.

### Models and keys

Open **API Keys** to override the local configuration for this tab. For automatic setup, set `GROQ_API_KEY` and `TAVILY_API_KEY` in a private `.env` file and restart the server. Groq handles text generation with GPT-OSS 120B and falls back to GPT-OSS 20B. Voice transcription uses Whisper Large V3 Turbo. No separate key is needed for browser speech synthesis.

### Voice

- **Dictate** records a question. **Finish** puts a transcript in the composer to edit before sending. **Cancel** discards the recording.
- Click **Voice chat** and allow microphone access. Speak when **Listening** appears, then click **Finish & send**. The question and written answer appear in the chat. The browser reads the summary or follow-up answer aloud. Click **Voice chat** again for another turn. Each recording ends automatically at one minute.
- Under **Settings → Assistant voice**, choose a browser voice and use **Preview** to hear a sample. The selection applies to spoken answers and the Listen button for this tab. Refreshing restores the browser default. Enable **Read typed replies aloud** to hear typed answers automatically.
- **Listen** and **Stop audio** use browser speech synthesis. The browser supplies the voice, which can vary by device and may use an online service. Playback is limited to roughly 900 characters.
- On localhost or HTTPS, MediaRecorder sends WebM or MP4 chunks approximately every 250 ms over the same-origin WebSocket at `/voice`. The server holds one turn in memory, up to 4 MiB. Only completed recordings go to [Groq Whisper](https://console.groq.com/docs/speech-to-text). Transcription runs after the turn ends. There are no live partial transcripts or always-on microphones.

### Sources, privacy and memory

- [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) returns up to 20 candidates with abstracts. The ranking uses 80% search position and 20% log-scaled citations, capped at 1,000. Citation count measures influence. It cannot establish accuracy, and works without indexed abstracts may be missing.
- PDF extraction uses pypdf on the app server. Upload one unlocked text PDF up to 10 MB, 150 pages and 600,000 extracted characters. Scanned files require OCR first. Selected passages, the question and recent conversation context go to Groq for generation. The full file is not sent to Groq.
- Inline IDs such as `[S1]` refer to **Sources & evidence** for that turn. Unknown references are flagged. Open **Read passage** to judge whether a claim is supported. Source scores are ranking heuristics.
- **Session-only context.** Typed and spoken follow-ups use recent messages and sources from the current topic. Select **New topic**, refresh the page or open a new tab to start fresh. ResearchMind has no login or saved chat library. Download a report before leaving if you want to keep it.

### Web research pipeline
1. **Intent Classification**: Automatically routes queries between **New Multi-Angle Research** and **RAG Follow-up Q&A**.
2. **Parallel 3-Angle Search**: Breaks queries into 3 complementary sub-questions and searches live web sources concurrently via `ThreadPoolExecutor` + Tavily.
3. **3-Factor Credibility Scoring Engine**: Deduplicates URLs across angles and scores sources on **Domain Authority**, **Recency**, and **Semantic Relevance**.
4. **Per-Session ChromaDB RAG**: Embeds ranked evidence into isolated `session_{uuid}` collections using lightweight ONNX embeddings (`all-MiniLM-L6-v2`) for fast cold starts and low memory footprint.
5. **Live Agent Pipeline Trace**: Real-time step-by-step execution trace in the UI (`Classify → Decompose → Parallel Search → Score → Synthesize → Embed`).
6. **PDF & Markdown Export + Suggested Follow-ups**: One-click downloadable PDF reports (via `fpdf2`), Markdown export, and AI-generated follow-up chips.
7. **BYOK (Bring Your Own Key) Support**: Reads `GROQ_API_KEY` and `TAVILY_API_KEY` from environment variables with an optional in-app API Keys popover for public demos.

---

## 🏗️ Architecture

```mermaid
flowchart TD
    Mic[Microphone] --> Socket[WebSocket] --> Whisper[Groq Whisper]
    Whisper --> User([Question])
    User --> Scope{Research source}
    Scope -->|Papers| Crossref[Abstract ranking]
    Scope -->|My PDF| PDF[Page retrieval]
    Crossref --> Focus[Grounded answer]
    PDF --> Focus
    Scope -->|Web| Classifier{Intent Classifier}

    Classifier -- New Research --> Decomposer[3-Angle Query Decomposer]
    Decomposer -- Parallel Search --> Search[Tavily Web Search]
    Search --> Scorer[Deduplication & 3-Factor Scorer]
    Scorer -- Top Sources --> VectorStore[(Per-Session ChromaDB)]
    Scorer --> Synthesizer[Structured report]
    Checks --> Export[PDF / Markdown Export and Follow-ups]

    Classifier -- Follow-up --> VectorRetrieve[Semantic Vector Retrieval]
    VectorRetrieve --> VectorStore
    VectorRetrieve --> Focus
    Synthesizer --> Checks[Citation checks]
    Focus --> Checks
    Checks --> Chat[Written reply and optional speech]
```

---

## 🚀 Run Locally

```bash
git clone https://github.com/bulbul-agarwalla/ResearchMind.git
cd ResearchMind

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Optional: set GROQ_API_KEY and TAVILY_API_KEY in .env or enter them via API Keys

streamlit run server.py
```

---

## Deployment

The [ResearchMind Space](https://huggingface.co/spaces/agarwallabulbul/ResearchMind) runs the Docker app on port 7860. Pushes to main sync through GitHub Actions using the repository secret HF_TOKEN. Configure GROQ_API_KEY and TAVILY_API_KEY in the Space secrets for shared access. Without them, visitors can supply their own keys in the app.

Launch **server.py** for the microphone WebSocket. Use a single server process with WebSocket forwarding. Restart the server after editing the voice package so the WebSocket and controls reload together. When the custom route is unavailable, including when running **app.py** directly, the same controls send one completed recording through Streamlit.

### Option 1: Render (Free Tier Ready)
- Push this repository to GitHub.
- Create a **New Blueprint** or **Web Service** on [render.com](https://render.com) — `render.yaml` is included.
- Set `GROQ_API_KEY` and `TAVILY_API_KEY` in Render's Environment Variables.

### Option 2: Docker (Railway / Fly.io / Cloud Run)
```bash
docker build -t researchmind .
docker run -p 7860:7860 \
  -e GROQ_API_KEY=your_key_here \
  -e TAVILY_API_KEY=your_key_here \
  researchmind
```
The container automatically binds to `${PORT:-7860}`.

### Option 3: Streamlit Community Cloud
- Connect the GitHub repo at [share.streamlit.io](https://share.streamlit.io), select `server.py`, and add `GROQ_API_KEY` / `TAVILY_API_KEY` in **Secrets**.

---

## 🧪 Running Tests

```bash
python -m pip install pytest
python -m pytest -q
python -m evaluation.benchmark
python -m evaluation.benchmark --semantic
```

See [experiment results and limitations](evaluation/RESULTS.md) for the offline comparison and optional live benchmark.
