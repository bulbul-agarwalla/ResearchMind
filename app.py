"""
ResearchMind — Agentic Chat-Based Research Assistant
Streamlit Custom UI Version - Fixed Layout
"""

# ── ChromaDB Streamlit Cloud Fix ──
import sys
import os
import html
try:
    __import__('pysqlite3')
    sys.modules['sqlite3'] = sys.modules.pop('pysqlite3')
except ImportError:
    pass
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

import streamlit as st
from uuid import uuid4
from datetime import datetime

# Ensure Streamlit Cloud correctly resolves local modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from agent.brain import ResearchAgent
from memory.chat_memory import ResearchMemory
from vector_store.store import VectorStore

# ── Page Config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="ResearchMind",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Session State Init ────────────────────────────────────────────────────────
if "screen" not in st.session_state:
    st.session_state.screen = "landing"
if "session_id" not in st.session_state:
    st.session_state.session_id = uuid4().hex
if "messages" not in st.session_state:
    st.session_state.messages = []
if "sources" not in st.session_state:
    st.session_state.sources = []
if "topic" not in st.session_state:
    st.session_state.topic = ""
if "memory" not in st.session_state:
    st.session_state.memory = ResearchMemory()
if "agent" not in st.session_state:
    st.session_state.agent = ResearchAgent()
if "vector_store" not in st.session_state:
    st.session_state.vector_store = VectorStore(session_id=st.session_state.session_id)

def _reset_session():
    st.session_state.memory.clear()
    st.session_state.vector_store.reset()
    st.session_state.messages = []
    st.session_state.sources = []
    st.session_state.topic = ""
    st.session_state.session_id = uuid4().hex
    st.session_state.vector_store = VectorStore(session_id=st.session_state.session_id)
    st.session_state.screen = "landing"

# ── Global CSS Injection ──────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Syne:wght@600;700;800&display=swap');

    /* Hide all Streamlit defaults */
    #MainMenu, header, footer, .stDeployButton { display: none !important; }
    .block-container { padding: 1.35rem clamp(1rem, 3.4vw, 3.25rem) 2rem !important; max-width: 1540px !important; }
    section[data-testid="stSidebar"] { display: none !important; }

    html, body, [data-testid="stAppViewContainer"], .stApp {
        background-color: #080b14 !important;
        font-family: 'DM Sans', sans-serif;
        color: #e9eaf2;
    }
    [data-testid="stAppViewContainer"] { background-image: radial-gradient(ellipse at 13% 0%, rgba(100,75,190,.13), transparent 34%), radial-gradient(ellipse at 92% 38%, rgba(49,83,143,.08), transparent 28%); }
    [data-testid="stHeader"] { background: transparent !important; }
    h1, h2, h3 { letter-spacing: -.025em; }
    
    /* Global scrollbar styling */
    ::-webkit-scrollbar { width: 6px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.1); border-radius: 10px; }

    /* Fix Streamlit button generic hover */
    .stButton > button {
        border-radius: 10px;
        transition: all 0.2s ease;
    }
    .stButton > button:focus {
        box-shadow: none !important;
        color: white !important;
    }

    /* Chat Input Override */
    [data-testid="stChatInputContainer"] {
        background: #101522 !important;
        border: 1px solid rgba(196,181,253,0.2) !important;
        border-radius: 18px !important;
        padding: 0.55rem !important;
        margin: .7rem 0 1rem !important;
        box-shadow: 0 18px 50px rgba(0,0,0,.18);
    }
    [data-testid="stChatInputContainer"] textarea {
        color: #f2f1f7 !important;
        font-family: 'DM Sans', sans-serif !important;
        font-size: .98rem !important;
    }
    
    /* Spinner override */
    .stSpinner > div > div {
        border-top-color: #8b5cf6 !important;
        border-right-color: transparent !important;
    }
    </style>
    """,
    unsafe_allow_html=True
)

if st.session_state.screen == "landing":
    # ── Screen 1: Landing Page ────────────────────────────────────────────────
    st.markdown(
        """
        <style>
        .block-container { padding: 0 !important; max-width: 100% !important; }
        [data-testid="stAppViewContainer"] { overflow-x: hidden; }
        .landing-shell { max-width: 1160px; margin: 0 auto; padding: 0 clamp(1.2rem, 4vw, 3rem); }
        .landing-nav { display:flex; align-items:center; justify-content:space-between; color:#f1eff8; }
        .landing-brand { display:flex; align-items:center; gap:11px; font:800 1.08rem 'Syne',sans-serif; letter-spacing:-.035em; }
        .landing-brand-mark { display:grid; place-items:center; width:34px; height:34px; border:1px solid rgba(190,168,255,.35); border-radius:11px; color:#c7b3ff; background:linear-gradient(145deg,rgba(148,112,255,.22),rgba(70,87,158,.12)); }
        .landing-nav-note { color:rgba(213,211,229,.48); font-size:.7rem; letter-spacing:.14em; text-transform:uppercase; }
        .landing-hero { max-width:990px; margin:0 auto; position:relative; }
        .landing-kicker { display:inline-flex; align-items:center; gap:10px; padding:8px 14px; border:1px solid rgba(196,181,253,.2); border-radius:999px; background:rgba(109,40,217,.1); color:#d8ccff; font-size:.73rem; font-weight:600; letter-spacing:.13em; text-transform:uppercase; }
        .landing-kicker:before { content:''; width:7px; height:7px; border-radius:50%; background:#b9a0ff; box-shadow:0 0 14px #a78bfa; }
        .landing-title { max-width:990px; margin:25px auto 20px; font-family:'Syne',sans-serif; font-size:clamp(3.25rem,8.3vw,6.7rem); font-weight:800; letter-spacing:-.075em; line-height:.94; background:linear-gradient(135deg,#fff 14%,#ded5ff 57%,#99afff); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }
        .landing-copy { max-width:670px; margin:0 auto; color:rgba(218,216,235,.68); font-size:clamp(1rem,2vw,1.13rem); line-height:1.8; }
        .landing-proof { display:flex; justify-content:center; flex-wrap:wrap; gap:10px; margin:30px auto 0; }
        .landing-proof span { border:1px solid rgba(255,255,255,.085); background:rgba(255,255,255,.035); color:rgba(224,220,241,.76); padding:9px 14px; border-radius:999px; font-size:.8rem; }
        .landing-proof i { color:#b9a0ff; font-style:normal; margin-right:7px; }
        @media (max-width: 640px) { .landing-shell { padding:0 1.2rem; } .landing-nav-note { display:none; } .landing-title { letter-spacing:-.055em; font-size:clamp(3.2rem,14vw,5.1rem); } .landing-proof { gap:8px; } .landing-proof span { font-size:.73rem; padding:8px 11px; } }
        .bg-orbs {
            position: fixed;
            top: 0; left: 0; right: 0; bottom: 0;
            background:
                radial-gradient(ellipse at 50% 38%, rgba(109,40,217,0.17) 0%, transparent 48%),
                radial-gradient(ellipse at 86% 74%, rgba(67,91,170,0.12) 0%, transparent 40%);
            z-index: 0;
            animation: orbsFloat 10s infinite alternate;
        }
        .star-field {
            position: fixed;
            top: 0; left: 0; right: 0; bottom: 0;
            background-image: radial-gradient(rgba(255,255,255,0.09) .7px, transparent .7px);
            background-size: 34px 34px;
            z-index: 0;
            opacity: 0.34;
            mask-image: linear-gradient(to bottom, black, transparent 85%);
        }
        @keyframes orbsFloat {
            from { transform: translateY(0) scale(1); }
            to { transform: translateY(-20px) scale(1.05); }
        }
        @keyframes pulse {
            0% { transform: scale(1); opacity: 1; }
            50% { transform: scale(1.5); opacity: 0.5; }
            100% { transform: scale(1); opacity: 1; }
        }
        @keyframes fadeUp {
            from { opacity: 0; transform: translateY(20px); }
            to { opacity: 1; transform: translateY(0); }
        }
        
        /* Specialized Landing Button */
        div[data-testid="stButton"] > button {
            background: linear-gradient(135deg, #6d28d9, #4338ca) !important;
            border: none !important;
            border-radius: 14px !important;
            box-shadow: 0 13px 36px rgba(94,65,190,0.28) !important;
            color: #ffffff !important;
            font-weight: 700 !important;
            padding: 1.12rem 1.35rem !important;
            font-size: 1rem !important;
            width: 100%;
        }
        div[data-testid="stButton"] > button:hover {
            transform: translateY(-2px) !important;
            box-shadow: 0 16px 42px rgba(109,82,200,0.4) !important;
        }
        </style>

        <div class="bg-orbs"></div>
        <div class="star-field"></div>
        """,
        unsafe_allow_html=True
    )
    
    st.markdown("<div class='landing-shell' style='position:relative; z-index:1; padding-top:1.35rem;'><div class='landing-nav'><div class='landing-brand'><span class='landing-brand-mark'>⌘</span>ResearchMind</div><span class='landing-nav-note'>Evidence, in every direction</span></div></div><div style='height: clamp(4.5rem, 12vh, 8rem);'></div>", unsafe_allow_html=True)
    
    st.markdown(
        """
        <div class="landing-shell landing-hero" style="z-index:1; text-align:center; animation:fadeUp .8s ease-out;">
            <div class="landing-kicker">A clearer way to explore</div>
            <h1 class="landing-title">Good questions<br>deserve real research.</h1>
            <p class="landing-copy">Explore a topic from multiple angles. ResearchMind finds web sources, weighs their credibility, and brings the evidence together in one readable report.</p>
            <div class="landing-proof"><span><i>↗</i>Live web research</span><span><i>◎</i>Credibility signals</span><span><i>✦</i>Cited synthesis</span><span><i>↻</i>Context-aware follow-ups</span></div>
        </div>
        """,
        unsafe_allow_html=True
    )
    
    st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)

    # Render Streamlit Button safely in columns
    _, col_btn, _ = st.columns([1, 1.35, 1])
    with col_btn:
        if st.button("Start Researching →", use_container_width=True):
            st.session_state.screen = "research"
            st.rerun()
            
    st.markdown("<div style='height: clamp(3rem, 8vh, 6rem);'></div>", unsafe_allow_html=True)

elif st.session_state.screen == "research":
    # ── Screen 2: Research Interface ──────────────────────────────────────────
    
    st.markdown(
        """
        <style>
        div[data-testid="stHorizontalBlock"] [data-testid="stButton"] > button {
            border-radius: 12px !important;
            background: rgba(255,255,255,.045) !important;
            border: 1px solid rgba(255,255,255,.09) !important;
            color: #dedbea !important;
            font-size: .84rem !important;
            font-weight: 600 !important;
            min-height: 2.7rem !important;
            transition: all .2s ease !important;
        }
        div[data-testid="stHorizontalBlock"] [data-testid="stButton"] > button:hover {
            background: rgba(148,117,238,.12) !important;
            border-color: rgba(177,151,255,.35) !important;
            color: #fff !important;
            transform: translateY(-1px);
        }
        .nav-btn [data-testid="stButton"] > button { min-height:2.3rem !important; background:rgba(255,255,255,.035) !important; border-radius:999px !important; padding:.35rem 1rem !important; white-space:nowrap !important; }
        .banner-btn [data-testid="stButton"] > button { width:auto !important; background:rgba(148,117,238,.1) !important; border:1px solid rgba(177,151,255,.26) !important; border-radius:12px !important; color:#e4d9ff !important; }
        .research-brand { display:flex; align-items:center; gap:11px; color:#f1eff8; font-family:'Syne',sans-serif; font-weight:800; font-size:1.12rem; letter-spacing:-.035em; }
        .research-brand-mark { display:grid; place-items:center; width:34px; height:34px; border:1px solid rgba(190,168,255,.34); border-radius:11px; color:#c9b7ff; background:linear-gradient(145deg,rgba(148,112,255,.2),rgba(70,87,158,.1)); }
        .research-brand small { display:block; margin-top:2px; color:rgba(210,207,225,.46); font:500 .67rem 'DM Sans',sans-serif; letter-spacing:.08em; text-transform:uppercase; }
        .workspace-rule { height:1px; border:0; margin:1rem 0 1.55rem; background:linear-gradient(90deg,rgba(193,175,255,.24),rgba(255,255,255,.055) 65%,transparent); }
        .workspace-title { color:#f0eef6; font:700 clamp(1.55rem,2.6vw,2.1rem) 'Syne',sans-serif; letter-spacing:-.045em; margin:0 0 .35rem; }
        .workspace-subtitle { color:rgba(214,211,228,.57); font-size:.9rem; line-height:1.65; margin:0 0 1.1rem; }
        .report-kicker { color:#bca6ff; font-size:.68rem; font-weight:700; letter-spacing:.15em; text-transform:uppercase; }
        .source-summary { display:flex; align-items:baseline; justify-content:space-between; gap:8px; margin:0 0 1.1rem; }
        .source-summary strong { color:#ece9f4; font:700 1rem 'Syne',sans-serif; }
        .source-summary span { color:rgba(214,211,228,.43); font-size:.72rem; }
        .source-panel { padding:1.15rem; border:1px solid rgba(255,255,255,.065); border-radius:19px; background:rgba(14,18,29,.66); }
        .source-card { background:linear-gradient(145deg,rgba(22,27,42,.96),rgba(15,19,31,.96)); border:1px solid rgba(255,255,255,.075); border-radius:15px; padding:1rem; margin:0 0 .7rem; transition:transform .2s ease,border-color .2s ease,background .2s ease; }
        .source-card:hover { transform:translateY(-2px); border-color:rgba(177,151,255,.25); background:#171c2c; }
        .source-meta { display:flex; align-items:center; justify-content:space-between; gap:.6rem; margin-bottom:.55rem; }
        .source-num { color:#a995e8; font-size:.64rem; font-weight:700; letter-spacing:.12em; text-transform:uppercase; }
        .source-score { color:#c8f0df; background:rgba(81,177,139,.09); border:1px solid rgba(112,210,168,.18); border-radius:999px; padding:3px 8px; font-size:.65rem; font-weight:700; white-space:nowrap; }
        .source-title { color:#f0eef6; font-weight:600; font-size:.88rem; line-height:1.5; margin-bottom:.3rem; }
        .source-url { color:rgba(187,178,214,.52); font-size:.69rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; margin-bottom:.85rem; display:block; }
        .score-label { display:flex; justify-content:space-between; align-items:center; color:rgba(213,211,228,.5); font-size:.68rem; margin-bottom:6px; }
        .score-label b { color:#d9ceff; font-weight:600; }
        .score-bar-bg { background:rgba(255,255,255,.07); height:4px; border-radius:8px; width:100%; overflow:hidden; }
        .score-bar-fill { background:linear-gradient(90deg,#8a70da,#b8a1ff); height:100%; border-radius:8px; }
        .empty-state { display:flex; flex-direction:column; align-items:flex-start; justify-content:center; min-height:176px; padding:1.2rem; color:rgba(214,211,228,.5); font-size:.83rem; line-height:1.55; border:1px dashed rgba(255,255,255,.12); border-radius:15px; background:rgba(255,255,255,.018); }
        .empty-state-icon { display:grid; place-items:center; width:34px; height:34px; border-radius:11px; margin-bottom:.8rem; color:#c3b1fa; background:rgba(148,117,238,.12); font-size:1rem; }
        .msg-bubble { max-width:88%; padding:1.1rem 1.25rem; margin-bottom:1.1rem; line-height:1.72; font-size:.94rem; }
        .msg-user { background:linear-gradient(135deg,rgba(111,83,187,.24),rgba(68,75,139,.19)); border:1px solid rgba(173,151,255,.2); border-radius:16px 16px 4px 16px; }
        .msg-ai { background:linear-gradient(145deg,rgba(20,25,39,.96),rgba(15,19,30,.96)); border:1px solid rgba(255,255,255,.07); border-radius:4px 16px 16px 16px; display:flex; gap:13px; }
        .ai-avatar { flex-shrink:0; width:31px; height:31px; border-radius:10px; background:linear-gradient(145deg,#8768d3,#4d5b9b); display:flex; align-items:center; justify-content:center; font-size:.9rem; }
        .msg-bubble p:last-child { margin-bottom:0; }
        .msg-bubble h1,.msg-bubble h2,.msg-bubble h3 { color:#f4f0fc; margin:0 0 .65rem; font-family:'Syne',sans-serif; }
        .msg-bubble h2 { font-size:1.2rem; letter-spacing:-.025em; }
        .msg-bubble h3 { font-size:1.02rem; }
        .msg-bubble a { color:#c5afff; text-decoration-color:rgba(197,175,255,.35); text-underline-offset:3px; }
        .msg-bubble ul,.msg-bubble ol { padding-left:1.25rem; margin-bottom:.9rem; }
        .msg-bubble li { color:#d4d1df; margin:.4rem 0; }
        .msg-bubble blockquote { border-left:2px solid #9a80e4; color:#c8c2d5; padding-left:.9rem; margin-left:0; }
        @media (max-width: 800px) { .msg-bubble { max-width:100%; } .source-panel { margin-top:1rem; } }
        
        /* Chat Input Styling */
        div[data-testid="stChatInput"] {
            background: transparent !important;
        }
        div[data-testid="stChatInput"] > div {
            background-color: #101522 !important;
            border: 1px solid rgba(196,181,253,.2) !important;
            border-radius: 18px !important;
            transition: all 0.2s ease;
        }
        div[data-testid="stChatInput"] > div:focus-within {
            border-color: rgba(177,151,255,.52) !important;
            box-shadow: 0 0 0 3px rgba(148,117,238,.09) !important;
        }
        div[data-testid="stChatInput"] div[data-baseweb="textarea"],
        div[data-testid="stChatInput"] div[data-baseweb="base-input"],
        div[data-testid="stChatInput"] textarea {
            background-color: transparent !important;
            color: #f1eff8 !important;
        }
        div[data-testid="stChatInput"] textarea::placeholder {
            color: rgba(196,181,253,.48) !important;
        }
        div[data-testid="stChatInput"] button {
            color: #d1c2ff !important;
            background-color: transparent !important;
        }
        div[data-testid="stChatInput"] button:hover {
            color: #ffffff !important;
            background-color: rgba(148,117,238,.18) !important;
            border-radius: 50% !important;
        }
        </style>
        """,
        unsafe_allow_html=True
    )
    
    # ── Top Nav (using Streamlit columns cleanly) ──
    col_logo, col_space, col_new, col_home = st.columns([3.6, 4.4, 1.2, 1.15])
    
    with col_logo:
        st.markdown("<div class='research-brand'><span class='research-brand-mark'>⌘</span><div>ResearchMind<small>Evidence, in every direction</small></div></div>", unsafe_allow_html=True)
    
    with col_new:
        st.markdown('<div class="nav-btn">', unsafe_allow_html=True)
        if st.button("New Topic", use_container_width=True):
            st.session_state.topic = ""
            st.session_state.messages = []
            st.session_state.sources = []
            st.session_state.memory.clear()
            st.session_state.vector_store.reset()
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)
        
    with col_home:
        st.markdown('<div class="nav-btn">', unsafe_allow_html=True)
        if st.button("← Home", use_container_width=True):
            _reset_session()
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)

    st.markdown("<div class='workspace-rule'></div>", unsafe_allow_html=True)

    # ── Main Layout ──
    col_chat, col_sources = st.columns([2, 1], gap="large")
    
    with col_chat:
        st.markdown(
            """
            <style>
            .robot-wrapper {
                position: relative;
                width: 100px;
                height: 100px;
                margin: 0 auto 2rem auto;
            }
            .robot-glow {
                position: absolute;
                top: 50%; left: 50%;
                transform: translate(-50%, -50%);
                width: 120px;
                height: 120px;
                background: radial-gradient(circle, rgba(139,92,246,0.4) 0%, transparent 70%);
                filter: blur(20px);
                z-index: 0;
            }
            .robot-svg {
                position: relative;
                z-index: 1;
                animation: robotFloat 4s ease-in-out infinite;
            }
            @keyframes robotFloat {
                0%, 100% { transform: translateY(0); }
                50% { transform: translateY(-8px); }
            }
            @keyframes fadeBreath { 
                0%, 100% {opacity:0.3} 
                50% {opacity:1} 
            }
            .fade-breath {
                animation: fadeBreath 2s infinite ease-in-out;
            }
            .msg-bubble {
                max-width: 85%;
                padding: 1rem 1.2rem;
                margin-bottom: 1.5rem;
                line-height: 1.6;
                font-size: 0.95rem;
            }
            .msg-user {
                background: rgba(109,40,217,0.2);
                border: 1px solid rgba(139,92,246,0.3);
                border-radius: 12px 0 12px 12px;
            }
            .msg-ai {
                background: rgba(255,255,255,0.04);
                border: 1px solid rgba(255,255,255,0.07);
                border-radius: 0 12px 12px 12px;
                display: flex;
                gap: 12px;
            }
            .ai-avatar {
                flex-shrink: 0;
                width: 32px;
                height: 32px;
                border-radius: 50%;
                background: linear-gradient(135deg, #6d28d9, #4338ca);
                display: flex;
                align-items: center;
                justify-content: center;
                font-size: 1rem;
            }
            /* Markdown styling inside AI bubble */
            .msg-bubble p:last-child { margin-bottom: 0; }
            .msg-bubble h1, .msg-bubble h2, .msg-bubble h3 { color: #fff; margin-top:0; font-family: 'Syne', sans-serif;}
            .msg-bubble a { color: #a5b4fc; }
            .msg-bubble ul, .msg-bubble ol { padding-left: 1.5rem; margin-bottom: 1rem; }
            </style>
            """,
            unsafe_allow_html=True
        )

        chat_container = st.container(height=690, border=False)

        with chat_container:
            if st.session_state.get("is_loading", False):
                st.markdown("<div style='height: 7vh;'></div>", unsafe_allow_html=True)
                st.markdown(
                    """
                    <div class="robot-wrapper fade-breath">
                        <div class="robot-glow"></div>
                        <svg class="robot-svg" viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">
                            <line x1="50" y1="15" x2="50" y2="30" stroke="#8b5cf6" stroke-width="3"/>
                            <circle cx="50" cy="15" r="4" fill="#c4b5fd"/>
                            <rect x="25" y="30" width="50" height="45" rx="12" fill="url(#botGrad)"/>
                            <rect x="35" y="40" width="12" height="6" rx="3" fill="#020510"/>
                            <circle cx="41" cy="43" r="1.5" fill="#ffffff" filter="drop-shadow(0 0 2px #fff)"/>
                            <rect x="53" y="40" width="12" height="6" rx="3" fill="#020510"/>
                            <circle cx="59" cy="43" r="1.5" fill="#ffffff" filter="drop-shadow(0 0 2px #fff)"/>
                            <circle cx="35" cy="60" r="3" fill="#818cf8"/>
                            <circle cx="45" cy="60" r="3" fill="#4ade80"/>
                            <line x1="55" y1="60" x2="65" y2="60" stroke="#020510" stroke-width="3" stroke-linecap="round"/>
                            <defs>
                                <linearGradient id="botGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                                    <stop offset="0%" stop-color="#6d28d9"/>
                                    <stop offset="100%" stop-color="#4338ca"/>
                                </linearGradient>
                            </defs>
                        </svg>
                    </div>
                    <div style="color:rgba(139,92,246,0.8); text-align:center; font-size: 0.9rem; margin-top:1rem;">Researching...</div>
                    """,
                    unsafe_allow_html=True
                )
            elif not st.session_state.messages:
                # ── Idle State ──
                st.markdown("<div style='height: 5vh;'></div>", unsafe_allow_html=True)
                st.markdown(
                    """
                    <div class="robot-wrapper">
                        <div class="robot-glow"></div>
                        <svg class="robot-svg" viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">
                            <line x1="50" y1="15" x2="50" y2="30" stroke="#8b5cf6" stroke-width="3"/>
                            <circle cx="50" cy="15" r="4" fill="#c4b5fd"/>
                            <rect x="25" y="30" width="50" height="45" rx="12" fill="url(#botGrad)"/>
                            <rect x="35" y="40" width="12" height="6" rx="3" fill="#020510"/>
                            <circle cx="41" cy="43" r="1.5" fill="#ffffff" filter="drop-shadow(0 0 2px #fff)"/>
                            <rect x="53" y="40" width="12" height="6" rx="3" fill="#020510"/>
                            <circle cx="59" cy="43" r="1.5" fill="#ffffff" filter="drop-shadow(0 0 2px #fff)"/>
                            <circle cx="35" cy="60" r="3" fill="#818cf8"/>
                            <circle cx="45" cy="60" r="3" fill="#4ade80"/>
                            <line x1="55" y1="60" x2="65" y2="60" stroke="#020510" stroke-width="3" stroke-linecap="round"/>
                            <defs>
                                <linearGradient id="botGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                                    <stop offset="0%" stop-color="#6d28d9"/>
                                    <stop offset="100%" stop-color="#4338ca"/>
                                </linearGradient>
                            </defs>
                        </svg>
                    </div>
                    <div class="report-kicker" style="text-align:center;">Your research desk</div>
                    <h2 class="workspace-title" style="text-align:center; margin-top:.55rem;">What shall we research today?</h2>
                    <div class="workspace-subtitle" style="text-align:center; margin:0 auto 1.6rem; max-width:470px;">Start with a question. We’ll follow the evidence, compare sources, and bring the findings together.</div>
                    """,
                    unsafe_allow_html=True
                )
                
                # Suggestion Chips
                col1, col2, col3 = st.columns(3)
                with col1:
                    if st.button("Quantum Computing", use_container_width=True):
                        st.session_state.prompt_trigger = "Quantum Computing"
                        st.rerun()
                with col2:
                    if st.button("Fusion Energy", use_container_width=True):
                        st.session_state.prompt_trigger = "Fusion Energy"
                        st.rerun()
                with col3:
                    if st.button("CRISPR Tech", use_container_width=True):
                        st.session_state.prompt_trigger = "CRISPR Breakthroughs"
                        st.rerun()

            else:
                # ── Active State ──
                for msg in st.session_state.messages:
                    if msg["role"] == "user":
                        st.markdown(
                            f"""
                            <div style="display:flex; justify-content:flex-end;">
                                <div class="msg-bubble msg-user">{html.escape(msg["content"])}</div>
                            </div>
                            """,
                            unsafe_allow_html=True
                        )
                    else:
                        import markdown as md
                        ai_html = md.markdown(msg["content"], extensions=["fenced_code", "tables"])
                        st.markdown(
                            f"""
                            <div style="display:flex;">
                                <div class="msg-bubble msg-ai">
                                    <div class="ai-avatar">🤖</div>
                                    <div style="flex-grow:1; overflow-x:hidden;">{ai_html}</div>
                                </div>
                            </div>
                            """,
                            unsafe_allow_html=True
                        )
                


                if len(st.session_state.messages) >= 4 and not st.session_state.get("is_loading", False):
                    st.markdown('<div class="banner-btn">', unsafe_allow_html=True)
                    if st.button("✦ Ask a new research question →", use_container_width=True):
                        st.session_state.topic = ""
                        st.session_state.messages = []
                        st.session_state.sources = []
                        st.session_state.memory.clear()
                        st.session_state.vector_store.reset()
                        st.rerun()
                    st.markdown('</div>', unsafe_allow_html=True)

        
        # ── Input Area ──
        prompt = st.chat_input("Research any topic, or ask a follow-up...")
        
        if st.session_state.get("prompt_trigger"):
            prompt = st.session_state.prompt_trigger
            st.session_state.prompt_trigger = None
            
        if prompt and not st.session_state.get("is_loading", False):
            st.session_state.messages.append({"role": "user", "content": prompt})
            st.session_state.is_loading = True
            st.rerun()

        if st.session_state.get("is_loading", False):
            user_msg = st.session_state.messages[-1]["content"]
            
            try:
                result = st.session_state.agent.run(
                    query=user_msg,
                    memory=st.session_state.memory,
                    vector_store=st.session_state.vector_store,
                )
                
                if result.get("error"):
                    ai_content = f"⚠️ Error: {result['error']}"
                else:
                    ai_content = result.get("report", "No report generated.")
                    st.session_state.sources = result.get("sources", [])
                
            except Exception as e:
                ai_content = f"⚠️ Error: {str(e)}"
                
            st.session_state.messages.append({"role": "assistant", "content": ai_content})
            st.session_state.is_loading = False
            st.rerun()

    with col_sources:
        html_str = '<div class="source-panel"><div class="source-summary"><strong>Sources</strong><span>Evidence behind this report</span></div>'

        if not st.session_state.sources:
            html_str += """<div class="empty-state">
    <span class="empty-state-icon">↗</span>
    Sources will appear here as your research takes shape.
</div>"""
        else:
            for i, src in enumerate(st.session_state.sources):
                title = html.escape(str(src.get("title", "Untitled Source")))
                url = html.escape(str(src.get("url", "#")), quote=True)
                score = src.get("score", 50)
                if isinstance(score, dict):
                    score = score.get("total", 50)
                    
                score_val = score
                try:
                    score_val = float(score_val)
                    score_pct = round(score_val * 100) if score_val <= 1.0 else round(score_val)
                except:
                    score_pct = 50
                score_pct = max(0, min(100, score_pct))
                    
                html_str += f"""<a href="{url}" target="_blank" rel="noopener noreferrer" style="text-decoration:none;">
<div class="source-card">
    <div class="source-meta"><span class="source-num">SOURCE {i+1}</span><span class="source-score">{score_pct}% score</span></div>
    <div class="source-title">{title}</div>
    <div class="source-url">{url}</div>
    <div class="score-label"><span>Credibility</span><b>{score_pct} / 100</b></div>
    <div class="score-bar-bg">
        <div class="score-bar-fill" style="width: {score_pct}%;"></div>
    </div>
</div>
</a>"""

        html_str += '</div>'
        st.markdown(html_str, unsafe_allow_html=True)
