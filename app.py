"""
ResearchMind — Agentic Chat-Based AI Research Assistant
"""

import html
import os
import re
import sys
from uuid import uuid4

# ChromaDB SQLite compatibility fix on Linux cloud hosts
try:
    __import__("pysqlite3")
    sys.modules["sqlite3"] = sys.modules.pop("pysqlite3")
except ImportError:
    pass
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import streamlit as st

from agent.brain import ResearchAgent
from agent.evidence import bibliography
from ui.workspace import (
    append_answer,
    api_menu,
    settings_menu,
    property_lens,
    property_checklist,
    source_details,
    source_picker,
)
from memory.chat_memory import ResearchMemory
from output.pdf_generator import generate_pdf
from ui.components import BRAND, HERE, hero, render_sources_panel, suggestions
from vector_store.store import VectorStore
from voice.controls import chat_prompt, clear_voice

# ── Page Config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="ResearchMind — AI Research Intelligence",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="collapsed",
)


# ── Session State Init ────────────────────────────────────────────────────────
def _init_state():
    defaults = {
        "suggestion_offset": 0,
        "pending": None,
        "session_id": uuid4().hex,
        "messages": [],
        "sources": [],
        "last_result": None,
        "depth": "standard",
        "groq_api_key": "",
        "tavily_api_key": "",
        "prompt_trigger": None,
        "mode": "Web",
        "paper": None,
        "level": "Standard",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

    if "memory" not in st.session_state:
        st.session_state.memory = ResearchMemory()
    if "agent" not in st.session_state:
        st.session_state.agent = ResearchAgent()
    if "vector_store" not in st.session_state:
        st.session_state.vector_store = VectorStore(session_id=st.session_state.session_id)


def _reset_topic():
    clear_voice()
    st.session_state.memory.clear()
    st.session_state.mode = "Web"
    st.session_state.paper = None
    st.session_state.pop("paper_id", None)
    st.session_state.vector_store.reset()
    st.session_state.messages = []
    st.session_state.sources = []
    st.session_state.last_result = None
    st.session_state.prompt_trigger = None
    st.session_state.session_id = uuid4().hex
    st.session_state.vector_store = VectorStore(session_id=st.session_state.session_id)
    st.session_state.pending = None


def render_navigation():
    with st.container(key="navbar", horizontal=True, vertical_alignment="center"):
        st.html(BRAND)
        api_menu()
        settings_menu()
        if state.messages and st.button("New topic", icon=":material/add:", type="primary"):
            _reset_topic()
            st.rerun()


def render_composer():
    with st.container(key="composer", gap="small"):
        input_slot = st.container()
        with st.container(key="tools"):
            left, right = st.columns([1, 1.2], gap="small", vertical_alignment="center", wrap=False)
            with left:
                source_picker()
            with right:
                prompt = chat_prompt(input_slot)
    if not state.memory.has_research():
        source_details()
    if prompt and prompt.strip():
        state.messages.append({"role": "user", "content": prompt.strip()})
        state.pending = prompt.strip()
        st.rerun()


def render_message(index, msg):
    if msg["role"] == "user":
        safe_text = html.escape(msg["content"]).replace("\n", "<br>")
        st.html(f'<div class="msg-user">{safe_text}</div>')
        return
    meta = msg.get("meta")
    if not meta:
        st.warning(msg["content"])
        return
    details = [meta["model_used"], f"{meta['elapsed_sec']}s"]
    if meta.get("raw_source_count"):
        details.append(f"{meta['raw_source_count']} scanned")
    if meta.get("avg_score"):
        details.append(f"Average score {meta['avg_score']}/100")
    st.html(
        '<div class="byline"><b>ResearchMind</b> '
        + " · ".join(html.escape(d) for d in details)
        + "</div>"
    )
    if meta.get("preview"):
        st.text(meta["preview"] if isinstance(meta["preview"], str) else msg["content"])
        st.caption("Add a Groq key under API Keys and ask again for an explanation.")
    else:
        st.markdown(re.sub(r"\s*<br\s*/?>\s*", " · ", msg["content"], flags=re.I))
    checks = meta.get("checks")
    if checks and (checks["unresolved"] or not checks["cited"]):
        st.warning(
            "Some references could not be matched. Check the source passages."
            if checks["unresolved"]
            else "No inline source IDs found. Check the evidence before relying on this answer."
        )
    if meta.get("chunks_indexed") == 0:
        st.caption("Vector index unavailable. Follow-ups will use excerpts from this chat.")
    if meta.get("sub_questions"):
        with st.expander("Research angles", icon=":material/alt_route:"):
            for question in meta["sub_questions"]:
                st.text(question)
    if meta.get("sources") and index < len(state.messages) - 1:
        with st.expander("Sources for this answer"):
            st.text(bibliography(meta["sources"]))


def render_actions(result):
    with st.container(horizontal=True, key="downloads"):
        st.download_button(
            "PDF report",
            icon=":material/download:",
            data=generate_pdf(result),
            file_name="researchmind_report.pdf",
            mime="application/pdf",
            on_click="ignore",
        )
        st.download_button(
            "Markdown",
            icon=":material/download:",
            data=result["report"] + "\n\n## Sources Used\n" + bibliography(result["sources"]),
            file_name="researchmind_report.md",
            mime="text/markdown",
            on_click="ignore",
        )
    if result.get("suggested_followups"):
        with st.container(key="followups", gap="xsmall"):
            st.html('<div class="eyebrow">Follow-up questions</div>')
            for i, question in enumerate(result["suggested_followups"]):
                if st.button(
                    question,
                    key=f"fq_{len(state.messages)}_{i}",
                    icon=":material/subdirectory_arrow_right:",
                ):
                    state.prompt_trigger = question
                    st.rerun()


def run_turn(prompt):
    with st.status("Researching…", expanded=True) as status:

        def on_step(stage, data):
            if stage == "paper":
                st.write(data["label"])
            elif data.get("status") == "done":
                line = {
                    "classify": (
                        "Checking sources from this chat"
                        if data.get("mode") == "followup"
                        else "Starting a new search"
                    ),
                    "decompose": f"Exploring {len(data.get('sub_questions', []))} research angles",
                    "search": f"Found {data.get('raw_count')} sources",
                    "score": f"Selected {data.get('top_count')} sources",
                    "embed": f"Indexed {data.get('chunks_indexed')} passages",
                    "retrieve": f"Retrieved {data.get('chunks_found')} passages",
                    "synthesize": "Prepared the answer",
                }.get(stage)
                if line:
                    st.write(line)

        result = state.agent.run(
            query=prompt,
            memory=state.memory,
            vector_store=state.vector_store,
            depth=state.depth,
            groq_api_key=state.groq_api_key or None,
            tavily_api_key=state.tavily_api_key or None,
            on_step=on_step,
            mode=state.mode,
            paper=state.paper,
            level=state.level,
        )
        if result.get("error"):
            status.update(label="Research interrupted", state="error")
            state.messages.append({"role": "assistant", "content": result["error"]})
            state.sources = []
            state.last_result = None
        else:
            status.update(label="Research complete", state="complete", expanded=False)
            append_answer(result)
    st.rerun()


_init_state()
state = st.session_state
st.html(HERE / "theme.css")
render_navigation()

if not state.messages:
    hero()
    with st.container(key="start", gap="medium"):
        render_composer()
        suggestions()
        if state.mode == "Web":
            property_lens()
else:
    with st.container(key="reader"):
        chat, evidence = st.columns([2.1, 1], gap="large")
        with chat:
            # Open at the beginning of the newest answer, even for long reports.
            with st.container(
                height=510, border=False, autoscroll=False, key=f"thread_{len(state.messages)}"
            ):
                current = len(state.messages) - (1 if state.pending else 2)
                if current > 0:
                    with st.expander("Earlier in this chat", icon=":material/history:"):
                        for index, msg in enumerate(state.messages[:current]):
                            render_message(index, msg)
                for index, msg in enumerate(state.messages[current:], current):
                    render_message(index, msg)
                if state.pending:
                    pending, state.pending = state.pending, None
                    run_turn(pending)
                if state.last_result:
                    render_actions(state.last_result)
            render_composer()
        with evidence:
            with st.container(key="evidence"):
                if state.paper:
                    st.text(f"{state.paper['name']} · {len(state.paper['pages'])} pages")
                render_sources_panel(state.sources, (state.last_result or {}).get("checks"))
                if state.mode == "Web" and state.last_result:
                    property_checklist(state.messages[0]["content"])
