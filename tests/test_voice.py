"""Exercise both the audio gateway and Groq request without a live microphone or key."""

from unittest.mock import patch

import httpx
import pytest
from starlette.applications import Starlette
from starlette.routing import WebSocketRoute
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from voice import speech, transport


@pytest.fixture
def client():
    return TestClient(
        Starlette(routes=[WebSocketRoute("/voice", transport.voice_socket)]),
        headers={"origin": "http://testserver"},
    )


def test_streamed_turn_and_cancel(client, monkeypatch):
    calls = []

    def fake(*args):
        calls.append(args)
        return "What is retrieval?"

    monkeypatch.setattr(transport, "transcribe", fake)
    session = transport.VoiceSession("test-override")
    for cancel in (True, False):
        with client.websocket_connect("/voice") as ws:
            ws.send_json({"token": session.token, "mime": "audio/webm"})
            assert ws.receive_json() == {"ready": True}
            ws.send_bytes(b"one")
            if cancel:
                continue
            ws.send_bytes(b"two")
            ws.send_text("finish")
            assert ws.receive_json() == {"transcript": "What is retrieval?"}
    assert calls == [(b"onetwo", "audio/webm", "test-override")]


def test_closed_topic_and_bad_origin(client):
    session = transport.VoiceSession("")
    session.revoke()
    with client.websocket_connect("/voice") as ws:
        ws.send_json({"token": session.token, "mime": "audio/mp4"})
        assert "error" in ws.receive_json()
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/voice", headers={"origin": "https://other.example"}):
            pass


def test_recording_size_limit(client, monkeypatch):
    monkeypatch.setattr(transport, "MAX_BYTES", 3)
    session = transport.VoiceSession("")
    with client.websocket_connect("/voice") as ws:
        ws.send_json({"token": session.token, "mime": "audio/mp4"})
        assert ws.receive_json()["ready"]
        ws.send_bytes(b"abcd")
        assert "error" in ws.receive_json()


def test_speech_and_silence(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(speech.VoiceError, match="Groq key"):
        speech.transcribe(b"abc", "audio/wav")
    for prob in (0.1, 0.95):
        response = httpx.Response(
            200,
            request=httpx.Request("POST", "https://example.com"),
            json={"text": " Hello! ", "segments": [{"no_speech_prob": prob}]},
        )
        with patch("httpx.Client.send", return_value=response) as send:
            if prob < 0.9:
                assert speech.transcribe(b"abc", "audio/wav", "fake") == "Hello!"
            else:
                with pytest.raises(speech.VoiceError, match="No speech"):
                    speech.transcribe(b"abc", "audio/wav", "fake")
            assert b"whisper-large-v3-turbo" in send.call_args.args[0].read()


def test_speech_uses_clean_summary_or_answer():
    result = {"report": "Long report", "sections": {"executive_summary": "**Works** well [S1]."}}
    assert speech.spoken_text(result) == "Works well."
    assert speech.spoken_text({"report": "See [paper](https://example.org)."}) == "See paper."
    assert speech.spoken_text({"report": "X" * 3000}).endswith("…")
    assert not speech.spoken_text({"sections": {"error": "failed"}})


@pytest.mark.parametrize("submit", [True, False])
@pytest.mark.parametrize("streamed", [True, False])
def test_voice_button_routes_and_selected_speaker(monkeypatch, streamed, submit):
    from types import SimpleNamespace
    from unittest.mock import Mock
    from voice import controls

    class State(dict):
        __getattr__ = dict.__getitem__
        __setattr__ = dict.__setitem__

    state = State(groq_api_key="", session_id="sample", messages=[], mode="Web",
                  prompt_trigger=None, last_result=None, voice_preferences={"speaker": "test-voice"})
    monkeypatch.setattr(controls.st, "session_state", state)
    monkeypatch.setattr(transport, "enabled", streamed)
    recording = {"text": "Hello"} if streamed else {"audio": "YWJj", "mime": "audio/webm"}
    event = SimpleNamespace(transcript={**recording, "submit": submit})
    bar = Mock(return_value=event)
    monkeypatch.setattr(controls, "_bar", bar)
    stt = Mock(return_value="Hello")
    monkeypatch.setattr(controls, "transcribe", stt)
    slot = Mock()
    slot.chat_input.return_value = None
    assert controls.chat_prompt(slot) == ("Hello" if submit else None)
    assert bar.call_args.kwargs["data"]["speaker"] == "test-voice"
    assert state.get("question_sample") == (None if submit else "Hello")
    if streamed:
        stt.assert_not_called()
    else:
        stt.assert_called_once_with(b"abc", "audio/webm", "")
    event.transcript = None
    state.messages = [{}, {"meta": True}]
    state.last_result = {"report": "Reply"}
    assert controls.chat_prompt(slot) is None
    assert bar.call_args.kwargs["data"]["auto"] is submit
    controls.clear_voice()
    assert "voice_reply_turn" not in state
