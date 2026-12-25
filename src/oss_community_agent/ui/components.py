"""Presentation helpers shared by the pages.

Functions that return a string return safe HTML: every dynamic value is escaped here.
"""

from __future__ import annotations

import html
from collections.abc import Iterable, Sequence
from typing import Any, Dict, NamedTuple, Optional

import streamlit as st
from streamlit.delta_generator import DeltaGenerator

from oss_community_agent.config import confidence_band
from oss_community_agent.ui.styles import TONES

URGENCY_TONE = {"critical": "bad", "high": "bad"}
BAND_TONE = {"high": "good", "medium": "warn", "low": "bad"}
STATUS_TONE = {"approved": "good", "rejected": "bad", "pending": "warn"}


class Column(NamedTuple):
    """A table column. Use the default kind for free text, "word" for short fixed labels, "num" for counts."""

    label: str
    kind: str = ""


def tag(text: str, tone: str = "neutral") -> str:
    """Return a small label."""
    foreground, background = TONES[tone]
    return f'<span class="oca-tag" style="color:{foreground};background:{background}">{html.escape(text)}</span>'


def confidence_tag(score: Optional[float], suffix: str = "") -> str:
    """Return the confidence percentage, coloured by its band."""
    return tag(f"{(score or 0) * 100:.0f}%{suffix}", BAND_TONE[confidence_band(score)])


def status_tag(status: str) -> str:
    """Return a request's status."""
    return tag(status.capitalize(), STATUS_TONE.get(status, "neutral"))


def request_tags(request: Dict[str, Any]) -> str:
    """Return urgency, intent, sentiment, confidence and sample tags for one request."""
    tags = []
    if request.get("urgency"):
        tags.append(tag(f"{request['urgency'].capitalize()} urgency", URGENCY_TONE.get(request["urgency"], "neutral")))
    if request.get("intent"):
        tags.append(tag(request["intent"]))
    if request.get("sentiment") == "frustrated":
        tags.append(tag("Frustrated", "warn"))
    band = confidence_band(request.get("agent_confidence"))
    tags.append(confidence_tag(request.get("agent_confidence"), f" confidence, {band}"))
    if request.get("is_demo"):
        tags.append(tag("Sample"))
    return f'<div class="oca-tags">{"".join(tags)}</div>'


def show_tags(markup: str) -> None:
    """Draw tags built by the functions above."""
    st.markdown(markup.replace("\n", " "), unsafe_allow_html=True)


def page_header(title: str) -> None:
    """Page heading without Streamlit's anchor link."""
    st.title(title, anchor=False)


def section(title: str, note: str = "") -> None:
    """Section heading with an optional one-line explanation."""
    st.subheader(title, anchor=False)
    if note:
        st.html(f'<div class="oca-muted oca-note">{html.escape(note)}</div>')


def label(text: str) -> None:
    """Small label above a block of content."""
    st.html(f'<p class="oca-label">{html.escape(text)}</p>')


def prose(text: str) -> None:
    """Plain text from a community post. Never interpreted as Markdown or HTML."""
    st.html(f'<p class="oca-prose">{html.escape(text)}</p>')


def notice(text: str, tone: str) -> None:
    """One line that needs attention."""
    foreground, background = TONES[tone]
    st.html(
        f'<div class="oca-notice" style="color:{foreground};background:{background};border-color:{foreground}">'
        f"{html.escape(text)}</div>"
    )


def empty_state(title: str, detail: str) -> None:
    """What to show when there is nothing to list."""
    st.html(f'<div class="oca-empty"><strong>{html.escape(title)}</strong><span>{html.escape(detail)}</span></div>')


def safety_indicator(dry_run: bool) -> None:
    """State whether approving a reply reaches Reddit."""
    foreground = TONES["good" if dry_run else "bad"][0]
    state, detail = ("Dry run", "nothing is posted") if dry_run else ("Live", "approved replies are posted")
    st.html(
        f'<div class="oca-safety" style="border-color:{foreground}">'
        f'<strong style="color:{foreground}">{state}:</strong> {detail}</div>'
    )


def kpis(figures: Sequence[tuple[str, Any, str]]) -> None:
    """Row of (label, value, note) figures that becomes 2 x 2 when space is short."""
    cells = "".join(
        f"<div><dt>{html.escape(name)}</dt><dd>{html.escape(str(value))}</dd>"
        + (f"<dd>{html.escape(note)}</dd>" if note else "")
        + "</div>"
        for name, value, note in figures
    )
    st.html(f'<div class="oca-fit"><dl class="oca-kpis" style="--count:{len(figures)}">{cells}</dl></div>')


def steps(stages: Iterable[Dict[str, Any]]) -> None:
    """The stages one question went through."""
    cells = "".join(
        f'<div><strong>{html.escape(s["name"])}</strong><span class="oca-muted">{html.escape(s["detail"])}</span></div>'
        for s in stages
    )
    st.html(f'<div class="oca-steps">{cells}</div>')


def cell(text: Any, note: str = "") -> str:
    """Escape a table cell, with an optional second line. Paths may break after a slash."""
    first, second = (html.escape(str(part)).replace("/", "/<wbr>") for part in (text, note))
    return first + (f"<small>{second}</small>" if note else "")


def table(columns: Sequence[Column], rows: Iterable[Sequence[str]]) -> None:
    """Full-width table whose text wraps. Cells must come from `cell` or a tag function."""
    classes = [f' class="oca-{column.kind}"' if column.kind else "" for column in columns]
    head = "".join(f"<th{c}>{html.escape(column.label)}</th>" for column, c in zip(columns, classes))
    body = "".join("<tr>" + "".join(f"<td{c}>{v}</td>" for v, c in zip(row, classes)) + "</tr>" for row in rows)
    st.html(f'<table class="oca-table"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>')


def wrapping_columns(name: str, spec: int | Sequence[float], **options: Any) -> list[DeltaGenerator]:
    """Columns that stack when their container is narrow, even if the browser window isn't."""
    with st.container(key=f"wrap_{name}"):
        return st.columns(spec, **options)


def system_status(health: Dict[str, Any]) -> None:
    """What is configured and working right now."""
    index = health["index"]
    has_llm = "/" in health["llm"]
    vector = index["vector_ready"]
    reddit = health["reddit_configured"]
    rows = [
        (
            "Posting",
            tag("Dry run", "good") if health["dry_run"] else tag("Live", "bad"),
            "Approved replies are simulated, never sent."
            if health["dry_run"]
            else "Approved replies are posted to Reddit.",
        ),
        (
            "Documentation",
            tag("ChromaDB", "good") if vector else tag("Keyword search", "warn"),
            f"{index['chunks']} excerpts from {index['files']} files",
        ),
        (
            "Drafting",
            tag("LLM", "good") if has_llm else tag("Quoting docs"),
            health["llm"] if has_llm else "Add an LLM key in Settings for written replies.",
        ),
        (
            "Reddit",
            tag("Credentials set", "good") if reddit else tag("Not set up"),
            "Ready to scan subreddits." if reddit else "Sample questions work without it.",
        ),
    ]
    table(
        [Column("Part", "word"), Column("State", "word"), Column("Detail", "word")],
        [(cell(name), state, cell(detail)) for name, state, detail in rows],
    )
