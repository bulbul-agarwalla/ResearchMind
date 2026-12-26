"""Workspace controls for research scope and the current session."""

import os

import streamlit as st

from agent.synthesizer import LEVELS
from utils.papers import read_paper
from voice.controls import voice_settings


def append_answer(result: dict):
    state = st.session_state
    sources = result["sources"]
    state.sources = sources
    state.last_result = result
    scores = [s["credibility_score"] for s in sources if s.get("credibility_score") is not None]
    meta = {**result, "avg_score": round(sum(scores) / len(scores)) if scores else 0}
    state.messages.append({"role": "assistant", "content": result["report"], "meta": meta})


def api_menu():
    state = st.session_state
    with st.popover("API Keys", icon=":material/key:", key="api"):
        st.markdown("**API connections**")
        for label, field, purpose in (
            ("Groq", "groq_api_key", "Answers and voice transcription"),
            ("Tavily", "tavily_api_key", "Live web search"),
        ):
            configured = bool(state[field] or os.getenv(field.upper()))
            status = "Configured" if configured else "Missing"
            st.caption(f"{purpose} · {status}")
            state[field] = st.text_input(
                f"{label} API key",
                value=state[field],
                placeholder="Use local key" if os.getenv(field.upper()) else "Enter key",
                type="password",
            )
        st.caption("Overrides apply to this session only.")


def settings_menu():
    state = st.session_state
    with st.popover("Settings", icon=":material/tune:", key="tuning"):
        st.markdown("**Research settings**")
        state.depth = st.segmented_control(
            "Research depth",
            ["quick", "standard", "deep"],
            format_func=str.title,
            default=state.depth,
            required=True,
            width="stretch",
            key="depth_setting",
        )
        st.caption("Quick uses up to 4 sources, Standard 5 and Deep 8.")
        state.level = st.segmented_control(
            "Explanation",
            list(LEVELS),
            default=state.level,
            required=True,
            key=f"level_{state.session_id}",
            width="stretch",
        )
        voice_settings()
        st.caption("Follow-ups use this chat only. New topic or a page refresh clears it.")


def source_picker():
    state = st.session_state
    if state.memory.has_research():
        label = {"Web": "Web research", "Papers": "Academic papers", "My PDF": "My PDF"}[state.mode]
        st.html(f'<div class="scope">{label} <i></i> {state.level}</div>')
        return
    icons = {"Web": "language", "Papers": "school", "My PDF": "description"}
    state.mode = st.segmented_control(
        "Research source",
        list(icons),
        format_func=lambda mode: f":material/{icons[mode]}: {mode}",
        default=state.mode,
        required=True,
        key=f"source_{state.session_id}",
        label_visibility="collapsed",
    )


def source_details():
    state = st.session_state
    locked = state.memory.has_research()
    if state.mode != "My PDF":
        state.paper = None
        if state.mode == "Papers":
            st.caption(
                "Ask about a topic to find Crossref abstracts. Follow-ups use the same papers. "
                "Ranking combines search position (80%) and citation count (20%)."
            )
        return
    if not locked:
        st.caption(
            "Text PDFs up to 10 MB and 150 pages. Selected passages go to Groq with your question."
        )
        file = st.file_uploader(
            "Choose paper",
            type="pdf",
            max_upload_size=10,
            key=f"upload_{state.session_id}",
            label_visibility="collapsed",
        )
        if not file:
            state.paper = None
        elif file.file_id != state.get("paper_id") or state.paper is None:
            state.paper = None
            try:
                with st.spinner("Reading paper…"):
                    state.paper = read_paper(file.getvalue(), file.name)
                    state.paper_id = file.file_id
            except ValueError as exc:
                st.warning(str(exc))
    if state.paper:
        st.text(f"{state.paper['name']} · {len(state.paper['pages'])} pages")


def property_lens():
    with st.expander("Property Lens · Research a neighbourhood", icon=":material/home_work:"):
        with st.form("property_lens_form"):
            location = st.text_input("Location", placeholder="Whitefield, Bengaluru", max_chars=180).strip()
            left, right = st.columns(2)
            kind = left.selectbox("Property type", ["Residential", "Commercial", "Land", "Rental market"])
            goal = right.selectbox("Research goal", [
                "Buying due diligence", "Investment outlook", "Rental demand", "Area comparison"
            ])
            if st.form_submit_button("Build brief"):
                if not location:
                    st.warning("Add a city or neighbourhood first.")
                    return
                st.session_state.prompt_trigger = (
                    f"Property brief · {location}\nReal estate due diligence for {kind.lower()} "
                    f"in {location}. Goal: {goal.lower()}. Research recent market price and supply "
                    "signals, rental demand and yields where credible data exists, transport and "
                    "infrastructure, climate hazards and local planning context. Separate facts "
                    "from estimates. State source dates, gaps and conflicting evidence. Avoid "
                    "inventing property-specific prices or legal conclusions."
                )
                st.rerun()


def property_checklist(query):
    if not any(term in query.casefold() for term in (
        "real estate", "property", "rental demand", "neighbourhood", "neighborhood", "land due diligence"
    )):
        return
    checks = [
        "Comparable market evidence reviewed", "Rental demand and supply checked",
        "Infrastructure timeline verified", "Flood and climate exposure checked",
        "Planning and title checks confirmed",
    ]
    with st.expander("Property review checklist"):
        progress = st.empty()
        done = sum(st.checkbox(item, key=f"property_{st.session_state.session_id}_{i}")
                   for i, item in enumerate(checks))
        progress.progress(done / len(checks), text=f"{done} of {len(checks)} steps complete")
        st.caption("Confirm legal, title and financial details with qualified local professionals.")
