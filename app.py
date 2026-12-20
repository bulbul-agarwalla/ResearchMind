"""ResearchMind: evidence-led research, presented as a calm workspace."""

import html
import os
import re
import sys
from datetime import datetime
from urllib.parse import urlparse
from uuid import uuid4

# ChromaDB compatibility on hosted Linux environments.
try:
    __import__("pysqlite3")
    sys.modules["sqlite3"] = sys.modules.pop("pysqlite3")
except ImportError:
    pass
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

import streamlit as st

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from agent.brain import ResearchAgent
from memory.chat_memory import ResearchMemory
from output.pdf_generator import generate_pdf
from vector_store.store import VectorStore

st.set_page_config(
    page_title="ResearchMind — Research workspace",
    page_icon="🔎",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Session state ─────────────────────────────────────────────────────────────
if "screen" not in st.session_state:
    st.session_state.screen = "home"
if "session_id" not in st.session_state:
    st.session_state.session_id = uuid4().hex
if "messages" not in st.session_state:
    st.session_state.messages = []
if "sources" not in st.session_state:
    st.session_state.sources = []
if "topic" not in st.session_state:
    st.session_state.topic = ""
    st.session_state.display_topic = False
if "active_report" not in st.session_state:
    st.session_state.active_report = None
if "active_result" not in st.session_state:
    st.session_state.active_result = None
if "history_read_only" not in st.session_state:
    st.session_state.history_read_only = False
if "report_history" not in st.session_state:
    st.session_state.report_history = []
if "memory" not in st.session_state:
    st.session_state.memory = ResearchMemory()
if "agent" not in st.session_state:
    st.session_state.agent = ResearchAgent()
if "vector_store" not in st.session_state:
    st.session_state.vector_store = VectorStore(session_id=st.session_state.session_id)


def reset_research_session():
    st.session_state.memory.clear()
    st.session_state.vector_store.reset()
    st.session_state.messages = []
    st.session_state.sources = []
    st.session_state.topic = ""
    st.session_state.active_report = None
    st.session_state.active_result = None
    st.session_state.history_read_only = False
    st.session_state.session_id = uuid4().hex
    st.session_state.vector_store = VectorStore(session_id=st.session_state.session_id)


def begin_research(query: str, display_title: str | None = None):
    query = query.strip()
    if not query:
        return
    st.session_state.topic = display_title or query
    st.session_state.display_topic = display_title is not None
    st.session_state.active_report = None
    st.session_state.messages.append({"role": "user", "content": query})
    st.session_state.is_loading = True
    st.session_state.screen = "research"
    st.rerun()


def friendly_topic_title(query: str) -> str:
    prefix = "Real estate due diligence for "
    if query.startswith(prefix) and " in " in query:
        location = query.rsplit(" in ", 1)[1].split(":", 1)[0].strip()
        if location:
            return f"Property brief · {location}"
    return query


def display_report(report: str):
    report = report or "No report was generated."
    report = re.sub(r"\s*<br\s*/?>\s*", " · ", report, flags=re.IGNORECASE)
    st.markdown(report, unsafe_allow_html=False)


# ── Shared visual system ──────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Syne:wght@600;700;800&display=swap');
    :root { --ink:#090c15; --panel:#111624; --panel-2:#151b2b; --line:rgba(255,255,255,.085); --muted:#9699aa; --text:#eeedf5; --violet:#b39af7; --mint:#a8e5c8; }
    #MainMenu, header, footer, .stDeployButton, section[data-testid="stSidebar"] { display:none !important; }
    .block-container { max-width:1480px !important; padding:1.25rem clamp(1rem,3.2vw,3rem) 3.5rem !important; }
    html, body, [data-testid="stAppViewContainer"], .stApp { background-color:var(--ink) !important; color:var(--text); font-family:'DM Sans',sans-serif; }
    [data-testid="stAppViewContainer"] { background-image:radial-gradient(ellipse at 12% 0%,rgba(112,82,187,.14),transparent 32%),radial-gradient(ellipse at 92% 35%,rgba(53,83,145,.08),transparent 29%); }
    [data-testid="stHeader"] { background:transparent !important; }
    h1,h2,h3 { letter-spacing:-.035em; }
    .stButton > button { min-height:2.7rem; border:1px solid var(--line); border-radius:12px; background:rgba(255,255,255,.045); color:#e4e1ed; font-weight:600; transition:all .2s ease; }
    .stButton > button:hover { background:rgba(161,132,239,.14); border-color:rgba(190,165,255,.34); color:#fff; transform:translateY(-1px); }
    .stButton > button:focus { box-shadow:0 0 0 2px rgba(179,154,247,.22) !important; }
    [data-testid="stChatInputContainer"] { background:#111624 !important; border:1px solid rgba(179,154,247,.24) !important; border-radius:17px !important; padding:.5rem !important; box-shadow:0 16px 46px rgba(0,0,0,.2); }
    [data-testid="stChatInputContainer"] textarea { color:#f2f1f7 !important; font: .97rem 'DM Sans',sans-serif !important; }
    [data-testid="stChatInputContainer"] textarea::placeholder { color:#85869a !important; }
    [data-testid="stChatInputContainer"] button { color:#c8b7fb !important; }
    [data-testid="stChatInputContainer"]:focus-within { border-color:rgba(188,164,255,.52) !important; }
    [data-testid="stDownloadButton"] button { width:100%; border-radius:11px; background:rgba(255,255,255,.04); }
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] { min-width:0 !important; }
    [data-testid="stMarkdownContainer"] { min-width:0 !important; max-width:100% !important; overflow-wrap:anywhere; }
    [data-testid="stMarkdownContainer"] table { display:block !important; width:100% !important; max-width:100% !important; table-layout:fixed !important; overflow-x:auto !important; border-collapse:separate; border-spacing:0; }
    [data-testid="stMarkdownContainer"] th,[data-testid="stMarkdownContainer"] td { min-width:0 !important; padding:.68rem .72rem !important; border:1px solid rgba(255,255,255,.075) !important; color:#c9c8d3 !important; font-size:.76rem !important; line-height:1.58 !important; vertical-align:top !important; white-space:normal !important; overflow-wrap:anywhere !important; word-break:break-word; }
    [data-testid="stMarkdownContainer"] th { background:rgba(145,119,216,.14) !important; color:#e3dcf4 !important; font-weight:700 !important; }
    [data-testid="stMarkdownContainer"] td { background:rgba(255,255,255,.018) !important; }
    [data-testid="stMarkdownContainer"] th:nth-child(1),[data-testid="stMarkdownContainer"] td:nth-child(1) { width:30% !important; }
    [data-testid="stMarkdownContainer"] th:nth-child(2),[data-testid="stMarkdownContainer"] td:nth-child(2) { width:38% !important; }
    [data-testid="stMarkdownContainer"] th:nth-child(3),[data-testid="stMarkdownContainer"] td:nth-child(3) { width:32% !important; }
    [data-testid="stVerticalBlockBorderWrapper"] { border:1px solid rgba(255,255,255,.075) !important; border-radius:19px !important; background:linear-gradient(145deg,rgba(19,24,38,.94),rgba(14,18,29,.94)) !important; }
    [data-testid="stVerticalBlockBorderWrapper"] > div { padding:1.1rem clamp(.8rem,2vw,1.4rem) !important; }
    [data-testid="stTabs"] [data-baseweb="tab-list"] { gap:.35rem; background:transparent; }
    [data-testid="stTabs"] [data-baseweb="tab"] { height:2.6rem; padding:0 .9rem; border-radius:10px; color:#9699aa; }
    [data-testid="stTabs"] [aria-selected="true"] { color:#e9e2ff !important; background:rgba(166,139,238,.1) !important; }
    [data-testid="stTabs"] [data-baseweb="tab-highlight"] { background:#a98ce9 !important; }
    [data-testid="stExpander"] { border:1px solid var(--line) !important; border-radius:13px !important; background:rgba(255,255,255,.018) !important; }
    .brand { display:flex; align-items:center; gap:.7rem; color:#f4f1fa; font:800 1.08rem 'Syne',sans-serif; letter-spacing:-.035em; }
    .brand-mark { display:grid; place-items:center; width:35px; height:35px; border-radius:11px; border:1px solid rgba(190,168,255,.32); background:linear-gradient(145deg,rgba(148,112,255,.2),rgba(70,87,158,.1)); color:#cbbaff; font-size:1rem; }
    .brand small { display:block; margin-top:2px; color:#88899d; font:500 .65rem 'DM Sans',sans-serif; letter-spacing:.09em; text-transform:uppercase; }
    .topline { height:1px; margin:1rem 0 1.8rem; background:linear-gradient(90deg,rgba(193,175,255,.24),rgba(255,255,255,.055) 70%,transparent); }
    .eyebrow { color:#bca6ff; font-size:.68rem; font-weight:700; letter-spacing:.15em; text-transform:uppercase; }
    .hero-title { max-width:780px; margin:.9rem 0 1rem; color:#f4f1fa; font:800 clamp(3.1rem,7.8vw,6.1rem)/.98 'Syne',sans-serif; letter-spacing:-.075em; }
    .hero-title span { background:linear-gradient(110deg,#d6c9ff,#91a8ef); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }
    .hero-copy { max-width:580px; margin:0; color:#a9a9b8; font-size:1.05rem; line-height:1.8; }
    .pill { display:inline-flex; align-items:center; gap:.55rem; border:1px solid rgba(192,169,255,.17); border-radius:999px; padding:.45rem .75rem; background:rgba(144,116,218,.08); color:#d3c6f4; font-size:.72rem; font-weight:600; letter-spacing:.04em; }
    .pill-dot { width:7px; height:7px; border-radius:50%; background:#82d9aa; box-shadow:0 0 12px rgba(130,217,170,.65); }
    .hero-art { position:relative; min-height:335px; display:flex; align-items:center; justify-content:center; overflow:hidden; border:1px solid rgba(255,255,255,.075); border-radius:24px; background:radial-gradient(circle at 50% 44%,rgba(130,99,202,.2),transparent 48%),linear-gradient(145deg,rgba(22,27,42,.92),rgba(12,16,27,.7)); }
    .orbit { position:absolute; width:245px; height:245px; border:1px solid rgba(197,180,255,.15); border-radius:50%; }
    .orbit:before,.orbit:after { content:''; position:absolute; inset:28px; border:1px solid rgba(197,180,255,.12); border-radius:50%; }
    .orbit:after { inset:58px; }
    .orbit-core { display:grid; place-items:center; width:83px; height:83px; border-radius:25px; color:#efe9ff; background:linear-gradient(145deg,#8b70d1,#4e5d99); box-shadow:0 20px 60px rgba(123,92,195,.38); font-size:2rem; }
    .orbit-node { position:absolute; display:grid; place-items:center; width:31px; height:31px; border-radius:10px; background:#1c2335; border:1px solid rgba(197,180,255,.25); color:#cbbaff; font-size:.8rem; }
    .node-one { top:29px; left:57px; } .node-two { right:36px; top:95px; } .node-three { bottom:45px; left:76px; }
    .art-caption { position:absolute; bottom:18px; left:20px; right:20px; display:flex; justify-content:space-between; color:#9798a9; font-size:.7rem; letter-spacing:.04em; }
    .section-title { margin:0; color:#f0eef6; font:700 1.45rem 'Syne',sans-serif; letter-spacing:-.045em; }
    .section-copy { margin:.35rem 0 1.05rem; color:#9294a5; font-size:.85rem; line-height:1.6; }
    .feature-card { min-height:145px; padding:1.1rem 1.15rem; border:1px solid var(--line); border-radius:16px; background:linear-gradient(145deg,rgba(22,27,42,.78),rgba(15,19,30,.64)); }
    .feature-icon { display:grid; place-items:center; width:34px; height:34px; margin-bottom:.8rem; border-radius:11px; color:#ccbaff; background:rgba(148,117,238,.12); font-size:.94rem; }
    .feature-card strong { display:block; color:#eeecf5; font-size:.88rem; }
    .feature-card p { margin:.32rem 0 0; color:#9091a0; font-size:.75rem; line-height:1.55; }
    .property-lens { padding:1.35rem clamp(1rem,2.4vw,2rem); border:1px solid rgba(168,229,200,.17); border-radius:20px; background:radial-gradient(ellipse at 92% 0%,rgba(93,155,127,.13),transparent 38%),linear-gradient(135deg,rgba(19,29,34,.92),rgba(15,19,30,.95)); }
    .property-lens h2 { margin:.38rem 0 .4rem; color:#f2f0f6; font:700 1.55rem 'Syne',sans-serif; letter-spacing:-.045em; }
    .property-lens p { max-width:760px; margin:0 0 1rem; color:#a6a8b2; font-size:.84rem; line-height:1.65; }
    .property-tag { display:inline-flex; margin:.25rem .3rem .1rem 0; padding:.35rem .58rem; border:1px solid rgba(168,229,200,.14); border-radius:999px; color:#b9dfcb; background:rgba(114,173,140,.07); font-size:.66rem; }
    .checklist-card { padding:1rem; margin:.85rem 0; border:1px solid rgba(168,229,200,.16); border-radius:15px; background:linear-gradient(145deg,rgba(22,32,35,.86),rgba(16,21,30,.92)); }
    .checklist-card h3 { margin:0 0 .2rem; color:#e9f2ec; font:700 .95rem 'Syne',sans-serif; }
    .checklist-card p { margin:0 0 .55rem; color:#929ba0; font-size:.7rem; }
    .checklist-progress { height:5px; overflow:hidden; margin:.4rem 0 .65rem; border-radius:9px; background:rgba(255,255,255,.08); }
    .checklist-progress span { display:block; height:100%; border-radius:9px; background:linear-gradient(90deg,#6cb88c,#b6e5c8); }
    .stat-card { padding:1rem 1.05rem; border:1px solid var(--line); border-radius:14px; background:rgba(255,255,255,.025); }
    .stat-value { color:#f1eef8; font:700 1.45rem 'Syne',sans-serif; }
    .stat-label { margin-top:.2rem; color:#898b9a; font-size:.69rem; text-transform:uppercase; letter-spacing:.1em; }
    .history-card { padding:.85rem 0; border-bottom:1px solid rgba(255,255,255,.06); }
    .history-query { color:#e4e0ed; font-size:.87rem; font-weight:600; line-height:1.45; }
    .history-meta { margin-top:.22rem; color:#858697; font-size:.69rem; }
    .workspace-heading { margin:.1rem 0 .35rem; color:#f2eff8; font:700 clamp(1.7rem,3vw,2.35rem) 'Syne',sans-serif; letter-spacing:-.05em; }
    .workspace-copy { color:#9293a3; font-size:.85rem; line-height:1.6; }
    .report-surface { padding:1.25rem clamp(1rem,2.5vw,2rem); border:1px solid rgba(255,255,255,.07); border-radius:19px; background:linear-gradient(145deg,rgba(19,24,38,.94),rgba(14,18,29,.94)); }
    .report-surface h1,.report-surface h2,.report-surface h3 { color:#f3f0f8; font-family:'Syne',sans-serif; letter-spacing:-.035em; }
    .report-surface h2 { padding:0 0 .5rem; margin:1.55rem 0 .75rem; border-bottom:1px solid rgba(190,168,255,.13); font-size:1.15rem; }
    .report-surface h2:first-child { margin-top:.3rem; }
    .report-surface p,.report-surface li { color:#c7c6d1; font-size:.9rem; line-height:1.78; }
    .report-surface li { margin:.4rem 0; }
    .followup-callout { padding:.85rem 1rem; margin:0 0 .7rem; border:1px solid rgba(179,154,247,.16); border-radius:14px; background:linear-gradient(110deg,rgba(125,96,190,.1),rgba(255,255,255,.02)); }
    .followup-callout strong { display:block; margin-top:.3rem; color:#e6e0f2; font-size:.84rem; font-weight:600; line-height:1.55; }
    .report-surface a { color:#c4adff; text-underline-offset:3px; }
    .report-surface blockquote { border-left:2px solid #a78ce8; color:#bdb8cc; }
    .source-panel { padding:1rem; border:1px solid var(--line); border-radius:18px; background:rgba(15,19,31,.75); }
    .source-card { display:block; margin:.65rem 0; padding:.9rem; border:1px solid rgba(255,255,255,.07); border-radius:14px; background:linear-gradient(145deg,rgba(25,30,46,.9),rgba(17,21,34,.9)); text-decoration:none !important; transition:transform .2s,border-color .2s; }
    .source-card:hover { transform:translateY(-2px); border-color:rgba(180,154,247,.28); }
    .source-row { display:flex; justify-content:space-between; align-items:center; gap:.5rem; margin-bottom:.45rem; }
    .source-index { color:#ab96e7; font-size:.61rem; font-weight:700; letter-spacing:.14em; }
    .score-chip { padding:.22rem .48rem; border-radius:999px; border:1px solid rgba(130,213,169,.2); background:rgba(91,174,132,.08); color:#bdebd3; font-size:.62rem; font-weight:700; white-space:nowrap; }
    .source-name { color:#eeecf4; font-size:.83rem; font-weight:600; line-height:1.48; }
    .source-domain { overflow:hidden; margin:.36rem 0 .75rem; color:#85879a; font-size:.67rem; text-overflow:ellipsis; white-space:nowrap; }
    .score-line { display:flex; justify-content:space-between; margin-bottom:.35rem; color:#8c8d9d; font-size:.65rem; }
    .score-line b { color:#d5c8ff; font-weight:600; }
    .score-track { height:4px; overflow:hidden; border-radius:10px; background:rgba(255,255,255,.08); }
    .score-fill { height:100%; border-radius:10px; background:linear-gradient(90deg,#8064ca,#b49bef); }
    .angle-card { padding:.8rem .85rem; margin:.5rem 0; border:1px solid rgba(255,255,255,.06); border-radius:12px; background:rgba(255,255,255,.025); color:#c6c3d1; font-size:.76rem; line-height:1.55; }
    .angle-card b { margin-right:.45rem; color:#bda8f5; }
    .empty-panel { padding:1.2rem; border:1px dashed rgba(255,255,255,.12); border-radius:14px; color:#9394a4; font-size:.78rem; line-height:1.6; }
    @media(max-width:850px) { .hero-title { font-size:clamp(3rem,13vw,5rem); } .hero-art { min-height:260px; margin-top:1.2rem; } .feature-card { min-height:125px; } }
    @media(prefers-reduced-motion:reduce) { *,*:before,*:after { animation-duration:.01ms !important; transition-duration:.01ms !important; } }
    </style>
    """,
    unsafe_allow_html=True,
)


def render_brand():
    st.markdown(
        '<div class="brand"><span class="brand-mark">⌘</span><div>ResearchMind<small>Evidence, in every direction</small></div></div>',
        unsafe_allow_html=True,
    )


def render_source_cards(sources, sort_mode="Highest credibility", query=""):
    ranked = []
    for source in sources:
        raw_score = source.get("credibility_score", source.get("score", 0))
        if isinstance(raw_score, dict):
            raw_score = raw_score.get("total", 0)
        try:
            score = float(raw_score)
            if score <= 1:
                score *= 100
        except (TypeError, ValueError):
            score = 0
        searchable = f"{source.get('title', '')} {source.get('url', '')}".casefold()
        if query and query.casefold() not in searchable:
            continue
        ranked.append((max(0, min(100, round(score))), source))
    ranked.sort(key=lambda item: item[0], reverse=sort_mode == "Highest credibility")

    if not ranked:
        st.markdown('<div class="empty-panel">Sources will appear here when a research report is ready.</div>', unsafe_allow_html=True)
        return

    for index, (score, source) in enumerate(ranked, 1):
        title = html.escape(str(source.get("title") or "Untitled source"))
        url = str(source.get("url") or source.get("source") or "#")
        safe_url = html.escape(url, quote=True)
        domain = html.escape(urlparse(url).netloc or "Open source")
        st.markdown(
            f'''<a class="source-card" href="{safe_url}" target="_blank" rel="noopener noreferrer">
                <div class="source-row"><span class="source-index">SOURCE {index:02d}</span><span class="score-chip">{score}% credible</span></div>
                <div class="source-name">{title}</div><div class="source-domain">↗ {domain}</div>
                <div class="score-line"><span>Credibility score</span><b>{score} / 100</b></div>
                <div class="score-track"><div class="score-fill" style="width:{score}%"></div></div>
            </a>''',
            unsafe_allow_html=True,
        )


def show_home():
    col_brand, col_action = st.columns([5, 1.15], vertical_alignment="center")
    with col_brand:
        render_brand()
    with col_action:
        if st.button("Open workspace →", use_container_width=True, key="open_workspace_top"):
            st.session_state.screen = "research"
            st.rerun()

    st.markdown('<div class="topline"></div>', unsafe_allow_html=True)

    hero_copy, hero_visual = st.columns([1.15, .85], gap="large", vertical_alignment="center")
    with hero_copy:
        st.markdown('<span class="pill"><span class="pill-dot"></span>Research, with receipts</span>', unsafe_allow_html=True)
        st.markdown(
            '<h1 class="hero-title">Turn a question<br>into <span>understanding.</span></h1>'
            '<p class="hero-copy">Search the live web from multiple angles, inspect source credibility, and get a clear report you can keep exploring.</p>',
            unsafe_allow_html=True,
        )
        st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
        if st.button("Start a new research session  ↗", key="hero_start", use_container_width=False):
            reset_research_session()
            st.session_state.screen = "research"
            st.rerun()
        st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)
        st.markdown('<span class="eyebrow">Used for questions big and small</span>', unsafe_allow_html=True)
        st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
        for column, label in zip(st.columns(4), ["Science", "Technology", "Business", "Health"]):
            with column:
                st.markdown(f'<span class="pill">{label}</span>', unsafe_allow_html=True)

    with hero_visual:
        st.markdown(
            '''<div class="hero-art"><div class="orbit"><span class="orbit-node node-one">↗</span><span class="orbit-node node-two">✦</span><span class="orbit-node node-three">◎</span></div>
            <div class="orbit-core">⌘</div><div class="art-caption"><span>SEARCH → VERIFY → SYNTHESIZE</span><span>01 / 03</span></div></div>''',
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    st.markdown(
        '<div class="property-lens"><span class="eyebrow" style="color:#a9d8bb">BUILT FOR REAL ESTATE RESEARCH</span>'
        '<h2>Meet Property Lens</h2><p>Turn a neighbourhood or property question into an evidence-led due diligence brief. Explore market signals, rental demand, infrastructure, climate exposure and planning context with sources beside the report.</p>'
        '<span class="property-tag">Market signals</span><span class="property-tag">Rental demand</span><span class="property-tag">Infrastructure</span><span class="property-tag">Climate risk</span><span class="property-tag">Planning context</span></div>',
        unsafe_allow_html=True,
    )
    with st.form("property_lens_form", clear_on_submit=False):
        property_cols = st.columns([1.35, 1, 1.25, .85], vertical_alignment="bottom")
        with property_cols[0]:
            property_location = st.text_input("Location", placeholder="e.g. Whitefield, Bengaluru")
        with property_cols[1]:
            property_type = st.selectbox("Property type", ["Residential", "Commercial", "Land", "Rental market"])
        with property_cols[2]:
            property_goal = st.selectbox("Research goal", ["Buying due diligence", "Investment outlook", "Rental demand", "Area comparison"])
        with property_cols[3]:
            run_property_lens = st.form_submit_button("Build brief ↗", use_container_width=True)
    if run_property_lens:
        if not property_location.strip():
            st.warning("Add a city or neighbourhood to start the Property Lens brief.")
        else:
            property_query = (
                f"Real estate due diligence for {property_type.lower()} in {property_location.strip()}: "
                f"{property_goal.lower()}. Research recent market price and supply signals, rental demand and yields where credible data exists, "
                "planned and existing transport/infrastructure, climate and environmental hazards, and relevant planning/zoning or regulatory context. "
                "Separate verified facts from estimates, note data gaps and conflicting evidence, state source dates, and avoid inventing property-specific prices or legal conclusions."
            )
            reset_research_session()
            begin_research(property_query, display_title=f"Property brief · {property_location.strip()}")

    st.markdown("<div style='height:40px'></div>", unsafe_allow_html=True)
    st.markdown('<h2 class="section-title">A better way to do the first hour of research.</h2><p class="section-copy">A useful answer starts with careful searching and stays connected to its sources.</p>', unsafe_allow_html=True)
    feature_cols = st.columns(4, gap="medium")
    features = [
        ("↗", "Search from every angle", "Break a broad question into focused lines of inquiry."),
        ("◎", "See the source quality", "Review credibility scores and open the original sources."),
        ("✦", "Read the whole picture", "Get key findings, deeper analysis, tensions, and gaps."),
        ("↻", "Keep asking", "Ask follow-ups with the previous research in context."),
    ]
    for col, (icon, title, description) in zip(feature_cols, features):
        with col:
            st.markdown(f'<div class="feature-card"><span class="feature-icon">{icon}</span><strong>{title}</strong><p>{description}</p></div>', unsafe_allow_html=True)

    st.markdown("<div style='height:38px'></div>", unsafe_allow_html=True)
    left, right = st.columns([1.4, .6], gap="large")
    with left:
        st.markdown('<h2 class="section-title">Pick up where you left off</h2><p class="section-copy">Recent reports stay available for this browser session.</p>', unsafe_allow_html=True)
        history = st.session_state.report_history[:5]
        if not history:
            st.markdown('<div class="empty-panel">Your recent research will appear here. Start with a topic such as fusion energy, the future of batteries, or a question of your own.</div>', unsafe_allow_html=True)
        for index, item in enumerate(history):
            item_col, button_col = st.columns([5, 1.2], vertical_alignment="center")
            with item_col:
                created = item.get("created", datetime.now().isoformat())
                st.markdown(f'<div class="history-card"><div class="history-query">{html.escape(friendly_topic_title(item.get("query", "Research report")))}</div><div class="history-meta">{html.escape(created[:16].replace("T", " · "))} · {len(item.get("result", {}).get("sources", []))} sources</div></div>', unsafe_allow_html=True)
            with button_col:
                if st.button("Open", key=f"history_open_{item['id']}", use_container_width=True):
                    st.session_state.active_report = item
                    st.session_state.screen = "research"
                    st.session_state.history_read_only = True
                    st.rerun()
    with right:
        st.markdown('<h2 class="section-title">Your session</h2><p class="section-copy">A quick look at your research library.</p>', unsafe_allow_html=True)
        stat1, stat2 = st.columns(2)
        with stat1:
            st.markdown(f'<div class="stat-card"><div class="stat-value">{len(st.session_state.report_history)}</div><div class="stat-label">Reports</div></div>', unsafe_allow_html=True)
        with stat2:
            total_sources = sum(len(item.get("result", {}).get("sources", [])) for item in st.session_state.report_history)
            st.markdown(f'<div class="stat-card"><div class="stat-value">{total_sources}</div><div class="stat-label">Sources</div></div>', unsafe_allow_html=True)
        st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
        if st.button("Clear recent reports", key="clear_history", use_container_width=True):
            st.session_state.report_history = []
            st.rerun()

    prompt = st.chat_input("What would you like to understand?")
    if prompt:
        reset_research_session()
        begin_research(prompt)


def show_workspace():
    top_brand, spacer, home_col, new_col = st.columns([3.2, 3.4, 1.2, 1.25], vertical_alignment="center")
    with top_brand:
        render_brand()
    with home_col:
        if st.button("⌂  Home", key="go_home", use_container_width=True):
            st.session_state.screen = "home"
            st.rerun()
    with new_col:
        if st.button("＋  New topic", key="new_topic", use_container_width=True):
            reset_research_session()
            st.session_state.screen = "research"
            st.session_state.history_read_only = False
            st.rerun()

    st.markdown('<div class="topline"></div>', unsafe_allow_html=True)

    if st.session_state.get("history_read_only") and st.session_state.active_report:
        item = st.session_state.active_report
        query = friendly_topic_title(item.get("query", "Past report"))
        result = item.get("result", {})
        sources = result.get("sources", [])
        st.markdown('<div class="eyebrow">FROM YOUR RECENT REPORTS</div>', unsafe_allow_html=True)
        st.markdown(f'<h1 class="workspace-heading">{html.escape(query)}</h1><p class="workspace-copy">Saved in this browser session · Read-only report</p>', unsafe_allow_html=True)
        if st.button("Return to current research", key="return_current"):
            st.session_state.history_read_only = False
            st.rerun()
    else:
        query = friendly_topic_title(st.session_state.topic or "Your research desk")
        result = st.session_state.get("active_result", {}) or {}
        sources = st.session_state.sources
        st.markdown('<div class="eyebrow">RESEARCH WORKSPACE</div>', unsafe_allow_html=True)
        st.markdown(f'<h1 class="workspace-heading">{html.escape(query)}</h1>', unsafe_allow_html=True)
        if st.session_state.messages:
            count = len(sources)
            duration = result.get("elapsed_sec")
            meta = f"{count} sources" + (f" · {duration}s" if duration is not None else "")
            st.markdown(f'<p class="workspace-copy">Your research, organised around the evidence. <span style="color:#b9a6ed">{html.escape(meta)}</span></p>', unsafe_allow_html=True)
        else:
            st.markdown('<p class="workspace-copy">Ask a question or choose a starting point below. Follow-up questions use this session’s research context.</p>', unsafe_allow_html=True)

    report_col, source_col = st.columns([1.75, 1], gap="large")
    with report_col:
        if not st.session_state.messages and not (st.session_state.get("history_read_only") and st.session_state.active_report):
            st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)
            st.markdown('<div class="report-surface"><div class="eyebrow">A GOOD PLACE TO BEGIN</div><h2 style="margin-top:.5rem">What are you curious about?</h2><p class="workspace-copy">Try one of these questions or write your own below.</p></div>', unsafe_allow_html=True)
            ideas = ["Will sodium-ion batteries change energy storage?", "What is happening with fusion energy?", "How is AI changing drug discovery?", "What makes a city resilient to extreme heat?"]
            for first in range(0, len(ideas), 2):
                choices = st.columns(2, gap="small")
                for col, idea in zip(choices, ideas[first:first + 2]):
                    with col:
                        if st.button(idea, key=f"starter_{first}_{idea[:10]}", use_container_width=True):
                            begin_research(idea)
        elif st.session_state.get("is_loading", False):
            st.markdown('<div class="report-surface"><div class="eyebrow">RESEARCH IN PROGRESS</div><h2>Following the evidence…</h2><p class="workspace-copy">Looking across sources, comparing perspectives, and preparing your report.</p></div>', unsafe_allow_html=True)
            with st.spinner("ResearchMind is working through your question"):
                pass
        elif st.session_state.get("history_read_only") and st.session_state.active_report:
            with st.container(border=True):
                display_report(result.get("report", ""))
        elif st.session_state.get("active_result"):
            if st.session_state.active_result.get("is_followup"):
                last_question = next((message.get("content", "") for message in reversed(st.session_state.messages) if message.get("role") == "user"), "Follow-up research")
                st.markdown(f'<div class="followup-callout"><span class="eyebrow">FOLLOW-UP ANSWER</span><strong>{html.escape(last_question)}</strong></div>', unsafe_allow_html=True)
            with st.container(border=True):
                display_report(st.session_state.active_result.get("report", ""))
        else:
            for message in st.session_state.messages:
                if message["role"] == "user":
                    st.markdown(f'<div style="display:flex;justify-content:flex-end"><div class="report-surface" style="max-width:84%;margin:.5rem 0;background:rgba(105,81,170,.15)">{html.escape(message["content"])}</div></div>', unsafe_allow_html=True)
                else:
                    with st.container(border=True):
                        display_report(message["content"])

        if st.session_state.get("active_result") and not st.session_state.get("history_read_only"):
            export_cols = st.columns([1, 1, 3])
            pdf_result = dict(st.session_state.active_result)
            pdf_result["query"] = st.session_state.topic
            with export_cols[0]:
                try:
                    pdf_data = generate_pdf(pdf_result)
                except Exception:
                    st.warning("PDF export could not be prepared for this report. Markdown export is available below.")
                else:
                    st.download_button("↓  Download PDF", data=pdf_data, file_name="researchmind-report.pdf", mime="application/pdf", key="download_pdf")
            with export_cols[1]:
                st.download_button("↓  Markdown", data=st.session_state.active_result.get("report", ""), file_name="researchmind-report.md", mime="text/markdown", key="download_md")

    with source_col:
        st.markdown('<div class="source-panel"><div class="source-row"><strong style="font:700 1.04rem Syne;color:#efedf5">Evidence library</strong><span class="eyebrow">SOURCES</span></div></div>', unsafe_allow_html=True)
        if sources:
            source_tab, angle_tab = st.tabs([f"Sources · {len(sources)}", "Research angles"])
            with source_tab:
                sort_mode = st.selectbox("Sort sources", ["Highest credibility", "Lowest credibility"], label_visibility="collapsed", key="source_sort")
                source_query = st.text_input("Find a source", placeholder="Filter by title or domain", label_visibility="collapsed", key="source_filter")
                render_source_cards(sources, sort_mode, source_query)
            with angle_tab:
                angles = result.get("sub_questions", [])
                if angles:
                    for index, angle in enumerate(angles, 1):
                        st.markdown(f'<div class="angle-card"><b>{index:02d}</b>{html.escape(str(angle))}</div>', unsafe_allow_html=True)
                else:
                    st.markdown('<div class="empty-panel">Research angles are not available for this follow-up.</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="empty-panel">Source links and credibility scores will appear here with your report.</div>', unsafe_allow_html=True)
        with st.expander("How source credibility is assessed"):
            st.write("Scores combine recency, relevance to the question, and domain quality. Open each source to review the original material and context.")

        is_property_research = any(term in query.casefold() for term in ("real estate", "property", "rental demand", "neighbourhood", "neighborhood", "land due diligence"))
        if is_property_research and not st.session_state.get("history_read_only"):
            checks = ["Comparable market evidence reviewed", "Rental demand and supply checked", "Infrastructure timeline verified", "Flood and climate exposure checked", "Planning and title checks confirmed"]
            done = sum(bool(st.session_state.get(f"property_check_{i}", False)) for i in range(len(checks)))
            st.markdown(f'<div class="checklist-card"><h3>Property review checklist</h3><p>{done} of {len(checks)} review steps marked complete</p><div class="checklist-progress"><span style="width:{done / len(checks) * 100:.0f}%"></span></div></div>', unsafe_allow_html=True)
            for index, item in enumerate(checks):
                st.checkbox(item, key=f"property_check_{index}")
            st.caption("Research support only. Confirm legal, title and financial details with qualified local professionals.")

    if not st.session_state.get("history_read_only"):
        prompt = st.chat_input("Ask a follow-up or research a new angle…")
        if prompt:
            if not st.session_state.messages:
                begin_research(prompt)
            else:
                st.session_state.messages.append({"role": "user", "content": prompt})
                st.session_state.is_loading = True
                st.rerun()

    if st.session_state.get("is_loading", False):
        user_query = st.session_state.messages[-1]["content"]
        with st.spinner("Searching and synthesizing evidence…"):
            result = st.session_state.agent.run(
                query=user_query,
                memory=st.session_state.memory,
                vector_store=st.session_state.vector_store,
            )
        st.session_state.active_result = result
        if not result.get("is_followup"):
            st.session_state.sources = result.get("sources", [])
        st.session_state.messages.append({"role": "assistant", "content": result.get("report", "No report generated.")})
        st.session_state.is_loading = False
        if not result.get("error"):
            st.session_state.report_history.insert(0, {
                "id": uuid4().hex[:10],
                "query": (st.session_state.topic if st.session_state.get("display_topic") else user_query) or user_query,
                "research_query": user_query,
                "created": datetime.now().isoformat(timespec="minutes"),
                "result": result,
            })
            st.session_state.report_history = st.session_state.report_history[:10]
        st.rerun()


if st.session_state.screen == "home":
    show_home()
else:
    show_workspace()
