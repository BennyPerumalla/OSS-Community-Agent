"""Presentation helpers shared by the pages. All dynamic text is HTML-escaped."""

from __future__ import annotations

import html
from typing import Any, Dict, Optional

import streamlit as st

from oss_community_agent.config import confidence_band

_PALETTE = {
    "red": ("#fee2e2", "#991b1b"),
    "amber": ("#fef3c7", "#92400e"),
    "green": ("#d1fae5", "#065f46"),
    "blue": ("#dbeafe", "#1e40af"),
    "violet": ("#ede9fe", "#5b21b6"),
    "grey": ("#e2e8f0", "#334155"),
}
_URGENCY = {
    "critical": ("red", "\U0001f6a8 Critical"),
    "high": ("amber", "\u26a1 High urgency"),
    "normal": ("grey", "Normal urgency"),
    "low": ("grey", "Low urgency"),
}
_INTENT = {
    "Bug Report": ("red", "\U0001f41e Bug Report"),
    "FAQ": ("blue", "\U0001f4ac FAQ"),
    "Feature Request": ("violet", "\u2728 Feature Request"),
    "New Contributor": ("green", "\U0001f331 New Contributor"),
}
_BAND_COLOUR = {"high": "green", "medium": "amber", "low": "red"}


def badge(text: str, colour: str = "grey") -> str:
    """Return a pill-shaped label."""
    background, foreground = _PALETTE[colour]
    return f'<span class="pill" style="background:{background};color:{foreground}">{html.escape(text)}</span>'


def confidence_badge(score: Optional[float]) -> str:
    """Badge showing the retrieval confidence and its band."""
    band = confidence_band(score)
    return badge(f"{(score or 0) * 100:.0f}% confidence \u00b7 {band}", _BAND_COLOUR[band])


def request_badges(request: Dict[str, Any]) -> str:
    """Urgency, intent, sentiment, confidence and demo badges for one request."""
    badges = []
    if request.get("urgency"):
        colour, label = _URGENCY.get(request["urgency"], ("grey", request["urgency"]))
        badges.append(badge(label, colour))
    if request.get("intent"):
        colour, label = _INTENT.get(request["intent"], ("grey", request["intent"]))
        badges.append(badge(label, colour))
    if request.get("sentiment") == "frustrated":
        badges.append(badge("\U0001f624 Frustrated", "amber"))
    badges.append(confidence_badge(request.get("agent_confidence")))
    if request.get("is_demo"):
        badges.append(badge("Sample question", "violet"))
    return f'<div class="pills">{"".join(badges)}</div>'


def page_header(title: str, subtitle: str) -> None:
    """Consistent page heading."""
    st.markdown(
        f'<div class="page-header"><h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p></div>',
        unsafe_allow_html=True,
    )


def status_card(title: str, state: str, detail: str, colour: str = "green") -> None:
    """Small card with a coloured status line."""
    st.markdown(
        f'<div class="status-card"><h4>{html.escape(title)}</h4>{badge(state, colour)}'
        f"<p>{html.escape(detail)}</p></div>",
        unsafe_allow_html=True,
    )


def render_system_status(health: Dict[str, Any]) -> None:
    """Row of cards describing what is configured and working right now."""
    index = health["index"]
    has_llm = "/" in health["llm"]
    columns = st.columns(4)
    with columns[0]:
        if health["dry_run"]:
            status_card("Posting", "Dry run", "Approved replies are simulated, never sent.", "blue")
        else:
            status_card("Posting", "Live", "Approved replies are posted to Reddit.", "red")
    with columns[1]:
        status_card(
            "Documentation index",
            "ChromaDB ready" if index["vector_ready"] else "Keyword search",
            f"{index['chunks']} chunks from {index['files']} files",
            "green" if index["vector_ready"] else "amber",
        )
    with columns[2]:
        status_card(
            "Drafting",
            "LLM configured" if has_llm else "Quoting docs",
            health["llm"] if has_llm else "Add an LLM key in Settings for written replies.",
            "green" if has_llm else "grey",
        )
    with columns[3]:
        configured = health["reddit_configured"]
        status_card(
            "Reddit",
            "Credentials set" if configured else "Not configured",
            "Ready to scan subreddits." if configured else "Sample questions work without it.",
            "green" if configured else "grey",
        )
