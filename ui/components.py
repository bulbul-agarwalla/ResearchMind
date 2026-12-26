"""Visual components for ResearchMind's start screen and evidence reader."""

from base64 import b64encode
import html
from pathlib import Path

import streamlit as st

from agent.evidence import safe_url

HERE = Path(__file__).parent

_MARK = (
    """
<svg xmlns="http://www.w3.org/2000/svg" aria-hidden="true" viewBox="0 0 42 42" width="40" height="40" fill="none">
  <defs>
    <linearGradient id="iridescent" x1="0" y1="0" x2="100%" y2="100%">
      <stop stop-color="#77dfef"/><stop offset=".5" stop-color="#aea6ff"/><stop offset="1" stop-color="#efb8ff"/>
    </linearGradient>
  </defs>
  <g stroke="url(#iridescent)" stroke-width="1.9">
"""
    + "".join(
        f'<ellipse cx="21" cy="21" rx="18" ry="8.8" transform="rotate({angle} 21 21)"/>'
        for angle in (0, 36, 72, 108, 144)
    )
    + """
  </g><circle cx="21" cy="21" r="3.2" fill="#efe9ff"/>
</svg>
"""
)
BRAND = (
    '<div class="brand"><img width="40" height="40" alt="" src="data:image/svg+xml;base64,'
    + b64encode(_MARK.encode()).decode()
    + '">ResearchMind</div>'
)

_orbit = st.components.v2.component(
    "researchmind_orbit",
    html="""
        <style>
        canvas {display:block;width:100%;height:clamp(210px,31vh,342px);
          mask-image:linear-gradient(transparent,#000 10%,#000 91%,transparent)}
        @media(max-width:620px){canvas{height:clamp(156px,23vh,216px)}}
        </style>
        <canvas aria-hidden="true"></canvas>
    """,
    js=(HERE / "orbit.js").read_text(),
)


def hero():
    with st.container(key="vista"):
        _orbit(key="orb")
    st.html(
        """
        <div class="hero-copy">
            <h1>What shall we <em>explore?</em></h1>
            <p>Search the web, discover papers or ask questions about your own PDF.</p>
        </div>"""
    )


SUGGESTIONS = {
    "Web": [
        ("orbit", "What happens beyond a black hole’s horizon?"),
        ("psychology", "How does the brain turn experiences into memories?"),
        ("eco", "How can cities stay cool without air conditioning?"),
        ("rocket_launch", "How could we build a base on the Moon?"),
        ("graphic_eq", "Why does music bring back memories?"),
        ("waves", "How do whales communicate across oceans?"),
        ("bolt", "Could sand batteries store solar energy?"),
        ("auto_awesome", "How do AI models learn to reason?"),
        ("forest", "How do trees share nutrients underground?"),
    ],
    "Papers": [
        ("solar_power", "Solar panel efficiency"),
        ("neurology", "Sleep and memory consolidation"),
        ("eco", "Climate impacts on coral reefs"),
        ("hearing", "Automatic speech recognition"),
        ("psychology", "Attention in language models"),
        ("battery_charging_full", "Lithium ion battery recycling"),
    ],
    "My PDF": [
        ("menu_book", "Explain the main idea in plain language."),
        ("biotech", "Walk me through the methods."),
        ("troubleshoot", "What are the study’s limitations?"),
        ("lightbulb", "Summarize the key findings."),
        ("query_stats", "How did the authors evaluate the results?"),
        ("help_outline", "What questions remain unanswered?"),
    ],
}


def suggestions():
    state = st.session_state
    items = SUGGESTIONS[state.mode]
    with st.container(key="suggestions", gap="small"):
        with st.container(horizontal=True, vertical_alignment="center"):
            st.html('<div class="eyebrow">Try a question</div>')
            if st.button("Shuffle", type="tertiary", icon=":material/shuffle:"):
                state.suggestion_offset += 3
        with st.container(key="ideas"):
            cols = st.columns(3, gap="small")
            for i, col in enumerate(cols):
                icon, question = items[(state.suggestion_offset + i) % len(items)]
                if col.button(
                    question,
                    icon=f":material/{icon}:",
                    key=f"idea_{i}",
                    disabled=state.mode == "My PDF" and not state.paper,
                    width="stretch",
                ):
                    state.prompt_trigger = question
                    st.rerun()


def render_sources_panel(sources: list[dict], checks: dict | None = None) -> None:
    """Render the right-hand Sources & Credibility Inspector panel."""
    parts = [
        '<div class="sources-panel">',
        '<div class="panel-header">Sources &amp; evidence</div>',
    ]

    if not sources:
        parts.append(
            '<div class="empty-state">'
            "Source passages will appear here after your first answer."
            "</div>"
        )
    else:
        cited = (checks or {}).get("cited", [])
        parts.append(
            f'<p class="angle-item">{len(cited)} of {len(sources)} sources cited. '
            "Open a passage to check the claim.</p>"
        )
        for i, src in enumerate(sources, 1):
            title = html.escape(src["title"])
            url = src.get("url", "")
            if safe_url(url):
                title = f'<a href="{html.escape(url)}" target="_blank" rel="noopener noreferrer" style="color:inherit">{title} ↗</a>'
            angle = html.escape(src.get("angle") or "Evidence")
            score = src.get("credibility_score")
            factors = []
            if score is not None:
                factors.append(f"Score {score}/100")
                for name in ("domain", "recency", "relevance"):
                    if src.get(name + "_score") is not None:
                        factors.append(f"{name.title()} {src[name + '_score']}")
            if "citations" in src:
                factors.append(f"{src['citations']:,} citations")
            chips = "".join(f'<span class="factor-chip">{html.escape(item)}</span>' for item in factors)
            info = " · ".join(
                str(src[k]) for k in ("authors", "venue", "published_date", "domain") if src.get(k)
            )
            badge = '<span class="source-num" style="color:#6ee7b7">Cited</span>' if i in cited else ""
            parts.append(
                '<div class="source-card">'
                f'<div class="source-top"><span class="source-num">[S{i}] · {angle}</span>{badge}</div>'
                f'<div class="source-title">{title}</div>'
                f'<div class="source-domain">{html.escape(info)}</div>'
                f'<div class="factor-row">{chips}</div>'
                '<details class="angle-item" style="overflow-wrap:anywhere">'
                '<summary style="cursor:pointer;color:#c4b5fd">Read passage</summary>'
                f'{html.escape(src.get("content", ""))}</details></div>'
            )

    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)
