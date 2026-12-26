"""Voice controls for the existing chat composer."""

from base64 import b64decode
from pathlib import Path
import os

import streamlit as st

from voice import transport
from voice.speech import MAX_BYTES, MAX_SECONDS, VoiceError, spoken_text, transcribe

_assets = Path(__file__).parent
_bar = st.components.v2.component(
    "researchmind_voice_turn",
    html=(_assets / "bar.html").read_text(encoding="utf-8"),
    js=(_assets / "bar.js").read_text(encoding="utf-8"),
)
_selector = st.components.v2.component(
    "researchmind_speaker",
    html=(_assets / "selector.html").read_text(encoding="utf-8"),
    js=(_assets / "selector.js").read_text(encoding="utf-8"),
)


def _selected_voice() -> str:
    return st.session_state.get("voice_preferences", {}).get("speaker", "")


def voice_settings():
    _selector(
        key="voice_preferences",
        data={"selected": _selected_voice()},
        default={"speaker": ""},
        on_speaker_change=lambda: None,
    )
    st.toggle("Read typed replies aloud", key="read_aloud")


def clear_voice():
    st.session_state.pop("voice_reply_turn", None)
    session = st.session_state.pop("voice_session", None)
    if session:
        session.revoke()


def chat_prompt(input_slot) -> str | None:
    """Send typed and spoken questions through the same agent and memory."""
    state = st.session_state
    key = state.groq_api_key.strip()
    session = state.get("voice_session")
    if session and session.api_key != key:
        clear_voice()
        session = None
    if transport.enabled and not session:
        session = state.voice_session = transport.VoiceSession(key)

    latest = state.messages[-1] if state.messages else {}
    reply = spoken_text(state.last_result) if latest.get("meta") else ""
    bar_key = f"voice_{state.session_id}"
    event = _bar(
        key=bar_key,
        data={
            "speaker": _selected_voice(),
            "auto": state.get("voice_reply_turn") == len(state.messages)
            or state.get("read_aloud", False),
            "token": session.token if session else None,
            "configured": bool(key or os.getenv("GROQ_API_KEY")),
            "maxSeconds": MAX_SECONDS,
            "maxBytes": MAX_BYTES,
            "reply": reply,
            "turn": len(state.messages),
            "followup": bool((state.last_result or {}).get("sections", {}).get("answer")),
            "preview": bool((state.last_result or {}).get("preview")),
        },
        on_transcript_change=lambda: None,
    )
    input_key = f"question_{state.session_id}"
    # Keep the action and transcript together. A separate mode change would
    # rerun Streamlit and tear down the microphone before capture finishes.
    recording = event.transcript or {}
    if isinstance(recording, str):  # A tab opened before the voice buttons changed.
        recording = {"text": recording, "submit": event.auto}
    transcript = recording.get("text", "").strip()
    submit = recording.get("submit") is True
    if not session and recording.get("audio"):
        try:
            with st.spinner("Transcribing…"):
                audio = b64decode(recording["audio"], validate=True)
                transcript = transcribe(audio, recording.get("mime"), key)
        except (VoiceError, ValueError) as exc:
            st.warning(str(exc) if isinstance(exc, VoiceError) else "Please record again.")
            return None
    if transcript and not submit:
        st.session_state[input_key] = transcript

    placeholder = {
        "Web": "Ask a research question…",
        "Papers": "Search for an academic topic…",
        "My PDF": "Ask about your paper…",
    }[state.mode]
    entry = input_slot.chat_input(
        "Ask a follow-up question…" if state.messages else placeholder,
        key=input_key,
    )
    if state.prompt_trigger:
        prompt, state.prompt_trigger = state.prompt_trigger, None
        return prompt
    if transcript and submit:
        state.voice_reply_turn = len(state.messages) + 2
        return transcript
    return entry
