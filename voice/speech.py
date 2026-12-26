"""Transcribe one completed question and prepare concise text for browser TTS."""

import re

from groq import APIError, AuthenticationError, Groq, RateLimitError

from agent.llm import MissingAPIKeyError, get_groq_api_key

MAX_BYTES = 4 * 1024 * 1024
MAX_SECONDS = 60
FORMATS = {"audio/webm": "webm", "audio/mp4": "mp4", "audio/wav": "wav"}


class VoiceError(Exception):
    """A message safe to display in the chat UI."""


def transcribe(audio: bytes, mime: str, api_key: str = "") -> str:
    if not audio or len(audio) > MAX_BYTES or mime not in FORMATS:
        raise VoiceError("Please record a new question of up to one minute.")
    try:
        key = get_groq_api_key(api_key)
        with Groq(api_key=key, timeout=25, max_retries=0) as client:
            result = client.audio.transcriptions.create(
                file=(f"question.{FORMATS[mime]}", audio, mime),
                model="whisper-large-v3-turbo",
                response_format="verbose_json",
                temperature=0,
            )
    except (MissingAPIKeyError, AuthenticationError) as exc:
        raise VoiceError("Transcription is unavailable. Type your question instead.") from exc
    except RateLimitError as exc:
        raise VoiceError("Groq is busy. Please wait a moment or type your question.") from exc
    except APIError as exc:
        raise VoiceError("Couldn’t transcribe this recording. Try again or type instead.") from exc

    text = result.text.strip()
    segments = getattr(result, "segments", None)
    if not text or (segments and all(s.get("no_speech_prob", 0) > 0.9 for s in segments)):
        raise VoiceError("No speech detected. Please try again closer to the microphone.")
    return text


def spoken_text(result: dict | None) -> str:
    """Prefer the executive summary. Keep citations and formatting on screen."""
    if not result or result.get("error"):
        return ""
    sections = result.get("sections") or {}
    if sections.get("error"):
        return ""
    text = sections.get("executive_summary") or sections.get("answer") or result.get("report", "")
    text = re.split(r"(?im)^##\s+(?:Sources Used|Suggested Follow-ups)\b", text)[0]
    text = re.sub(r"(?s)```.*?```", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"https?://\S+|\[[^\]]+\]|<[^>]+>", "", text)
    text = re.sub(r"(?m)^\s*(?:#{1,6}|[-+•])\s+|[\x60*_]", "", text)
    text = re.sub(r"\s+([.,!?;:])", r"\1", " ".join(text.split()))
    if len(text) > 900:
        end = max(text.rfind(mark, 0, 900) for mark in (". ", "! ", "? ", "। "))
        text = text[: end + 1] if end > 300 else text[:900].rsplit(" ", 1)[0] + "…"
    return text
