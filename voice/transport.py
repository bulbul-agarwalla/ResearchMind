"""Same-origin WebSocket for one microphone turn. Audio stays in memory."""

import asyncio
import secrets
import threading
from urllib.parse import urlsplit
from weakref import WeakValueDictionary

from starlette.websockets import WebSocket, WebSocketDisconnect

from voice.speech import FORMATS, MAX_BYTES, MAX_SECONDS, VoiceError, transcribe

# Session state owns each registration. The registry must not keep sessions alive.
_sessions = WeakValueDictionary()
_registry_lock = threading.Lock()
enabled = False


class VoiceSession:
    def __init__(self, api_key: str):
        self.token = secrets.token_urlsafe(32)
        self.api_key = api_key
        self.busy = threading.Lock()
        with _registry_lock:
            _sessions[self.token] = self

    def revoke(self):
        with _registry_lock:
            _sessions.pop(self.token, None)


async def receive_audio(socket: WebSocket) -> bytes:
    audio = bytearray()
    async with asyncio.timeout(MAX_SECONDS + 5):
        while True:
            frame = await socket.receive()
            if frame["type"] == "websocket.disconnect":
                raise WebSocketDisconnect()
            if frame.get("text") == "finish":
                return bytes(audio)
            chunk = frame.get("bytes")
            if not chunk or len(audio) + len(chunk) > MAX_BYTES:
                raise VoiceError("Recording too large or invalid. Try a shorter question.")
            audio.extend(chunk)


async def voice_socket(socket: WebSocket):
    origin = urlsplit(socket.headers.get("origin", ""))
    if origin.scheme not in ("http", "https") or origin.netloc != socket.headers.get("host"):
        await socket.close(code=1008)
        return

    await socket.accept()
    try:
        async with asyncio.timeout(5):
            start = await socket.receive_json()
        if not isinstance(start, dict) or not isinstance(start.get("token"), str):
            raise VoiceError("Invalid recording request.")
        with _registry_lock:
            session = _sessions.get(start["token"])
        if not session or start.get("mime") not in tuple(FORMATS):
            raise VoiceError("Please refresh the page and try again.")
        if not session.busy.acquire(blocking=False):
            raise VoiceError("A recording is already in progress.")
        try:
            await socket.send_json({"ready": True})
            audio = await receive_audio(socket)
            with _registry_lock:
                if session.token not in _sessions:
                    raise VoiceError("This topic has been closed.")
            text = await asyncio.to_thread(transcribe, audio, start["mime"], session.api_key)
            await socket.send_json({"transcript": text})
        finally:
            session.busy.release()
    except WebSocketDisconnect:
        return
    except (VoiceError, TimeoutError, ValueError, KeyError) as exc:
        message = str(exc) if isinstance(exc, VoiceError) else "Recording interrupted. Try again."
        await socket.send_json({"error": message})
    await socket.close()
