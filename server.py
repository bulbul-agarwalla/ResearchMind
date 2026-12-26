"""Serve Streamlit and the microphone WebSocket on the same port."""

import streamlit as st
from starlette.routing import WebSocketRoute

from voice import transport

transport.enabled = True
app = st.App("app.py", routes=[WebSocketRoute("/voice", transport.voice_socket)])
