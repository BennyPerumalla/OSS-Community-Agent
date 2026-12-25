"""Theme tokens and the app's only stylesheet.

Streamlit's own widgets are themed in `.streamlit/config.toml`. This module holds the same
colours for HTML components and charts, plus the few rules the theme file can't express.
Classes starting with `oca-` belong to `components.py`. Other rules target the `st-key-*`
classes that Streamlit adds for a widget's `key`, so they survive reruns and upgrades.
"""

from __future__ import annotations

from string import Template

import streamlit as st

CANVAS = "#FAFAF8"
SURFACE = "#FFFFFF"
SIDEBAR = "#F4F4F1"
BORDER = "#E5E7EB"
TEXT = "#111827"
MUTED = "#6B7280"
ACCENT = "#2B5C86"  # primary actions and active states only

# Semantic tones: (text, background). Used for triage, confidence and safety states.
TONES = {
    "good": ("#166534", "#EAF3EC"),
    "warn": ("#8A4B0F", "#FAF1DE"),
    "bad": ("#9B1C1C", "#FAECEB"),
    "neutral": ("#374151", "#EFEFEC"),
}

# Chart fills, checked for colour-blind separation and 3:1 contrast against CANVAS.
CHART = {"approved": "#4A9A72", "rejected": "#A32020", "pending": "#B7791F", "other": "#9CA3AF"}

_CSS = Template(
    """
:root {
  --oca-canvas: $canvas; --oca-surface: $surface; --oca-border: $border;
  --oca-text: $text; --oca-muted: $muted; --oca-accent: $accent;
}
.stApp { font-variant-numeric: tabular-nums; }
.stMainBlockContainer { max-width: 76rem; padding: 2.5rem 2rem 4rem; }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stSidebarUserContent"] { padding-top: 0; }
[data-testid="stCaptionContainer"] { color: $muted; opacity: 1; }

/* Up to 768px Streamlit floats the sidebar over the page. Keep it docked in a side-by-side window. */
@media (min-width: 40rem) and (max-width: 768px) {
  [data-testid="stMain"] { position: relative; flex: 1; width: auto; min-width: 0; }
  [data-testid="stSidebar"] { box-shadow: none; }
}

/* Columns wrap by the space they have, not the browser width, which ignores the sidebar. */
[class*="st-key-wrap_"] [data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
[class*="st-key-wrap_"] [data-testid="stColumn"] { min-width: min(100%, 17rem); }
[class*="st-key-wrap_filters"] [data-testid="stColumn"] { min-width: min(100%, 12rem); }

/* Navigation */
[class*="st-key-nav_"] button {
  justify-content: flex-start; min-height: 2.1rem; padding: 0.25rem 0.65rem;
  border-color: transparent; background: transparent; color: #374151; text-align: left;
}
[class*="st-key-nav_"] button :is(div, p, span:not(.stMarkdownBadge)) { width: 100%; text-align: left; }
[class*="st-key-nav_"] button p { display: flex; justify-content: space-between; align-items: center; }
[class*="st-key-nav_"] button:hover { background: #EAEAE6; color: $text; border-color: transparent; }
[class*="st-key-nav_"] [data-testid="stBaseButton-primary"],
[class*="st-key-nav_"] [data-testid="stBaseButton-primary"]:hover {
  background: #E3E9EF; color: $accent; font-weight: 600;
}

/* Queue list: rows with a clear selected state */
.st-key-queue_selection [role="radiogroup"] { gap: 0; border-top: 1px solid $border; }
.st-key-queue_selection [role="radiogroup"] > div {
  position: relative; width: 100%; padding: 0.55rem 0.5rem; border-bottom: 1px solid $border;
}
.st-key-queue_selection [role="radiogroup"] label { position: static; width: 100%; }
.st-key-queue_selection [role="radiogroup"] label::after { content: ""; position: absolute; inset: 0; cursor: pointer; }  /* the caption is outside the label, so stretch it over the row */
.st-key-queue_selection [role="radiogroup"] > div:hover { background: #F3F4F1; }
.st-key-queue_selection [role="radiogroup"] > div:has(input:checked) { background: #E9EEF3; }
.st-key-queue_selection [role="radiogroup"] > div:has(input:focus-visible) { outline: 2px solid $accent; outline-offset: -2px; }
.st-key-queue_selection [role="radiogroup"] label { background: transparent !important; }
.st-key-wrap_queue { container-type: inline-size; }
@container (max-width: 40rem) {  /* stacked: keep the review within reach below the list */
  .st-key-queue_selection { max-height: 16rem; overflow-y: auto; border-bottom: 1px solid $border; }
}
[class*="st-key-sources_"] pre { background: transparent; padding: 0; }

/* Reject is destructive, so it is red but never filled until the final step */
[class*="st-key-reject_"] button { color: ${bad}; border-color: #E3BDBA; }
[class*="st-key-reject_"] button:hover { color: ${bad}; border-color: ${bad}; background: ${bad_bg}; }

/* Text blocks */
.oca-brand { font-size: 1rem; font-weight: 600; margin: 0 0 0.6rem; }
.oca-safety { border-left: 3px solid; padding: 0.1rem 0 0.1rem 0.6rem; font-size: 0.87rem; line-height: 1.4; }
.oca-safety strong { font-weight: 600; }
.oca-label { color: $muted; font-size: 0.8rem; font-weight: 600; margin: 0; }
.oca-muted { color: $muted; font-size: 0.87rem; }
.oca-note { margin-top: -0.75rem; }
.oca-title { font-size: 1.15rem; font-weight: 600; line-height: 1.35; margin: 0; overflow-wrap: anywhere; }
.oca-prose { white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.55; margin: 0; }
.oca-notice { border-left: 3px solid; padding: 0.35rem 0.75rem; font-size: 0.9rem; margin-bottom: 0.35rem; }
.oca-empty { border: 1px solid $border; border-radius: 6px; padding: 1.25rem; }
.oca-empty strong { display: block; font-weight: 600; margin-bottom: 0.2rem; }
.oca-empty span { color: $muted; }

/* Tags: small, square-cornered, coloured only when the state matters */
.oca-tags { display: flex; flex-wrap: wrap; gap: 0.35rem; margin-bottom: 0.7rem; }
.oca-tag {
  display: inline-block; border-radius: 4px; padding: 0.05rem 0.4rem;
  font-size: 0.8rem; font-weight: 500; line-height: 1.5; white-space: nowrap;
}

/* Figures: 2 x 2, or one row when the container itself is wide enough */
.oca-fit { container-type: inline-size; }
.oca-fit > .oca-kpis {
  display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1px;
  margin: 0; padding: 0; background: $border; border: 1px solid $border; border-radius: 6px; overflow: hidden;
}
.oca-kpis > div { background: $surface; padding: 0.75rem 1rem; }
.oca-kpis > div:last-child:nth-child(odd) { grid-column: span 2; }
.oca-kpis dt { color: $muted; font-size: 0.83rem; }
.oca-kpis dd { margin: 0; font-size: 1.5rem; font-weight: 600; line-height: 1.35; }
.oca-kpis dd + dd { color: $muted; font-size: 0.8rem; font-weight: 400; }
@container (min-width: 40rem) {
  .oca-fit > .oca-kpis { grid-template-columns: repeat(var(--count), minmax(0, 1fr)); }
  .oca-kpis > div:last-child:nth-child(odd) { grid-column: auto; }
}

/* Steps of one workflow run */
.oca-steps { display: grid; grid-template-columns: repeat(auto-fit, minmax(9.5rem, 1fr)); gap: 0.6rem 1.25rem; }
.oca-steps div { border-top: 1px solid $border; padding-top: 0.4rem; font-size: 0.87rem; }
.oca-steps strong { display: block; font-weight: 600; }

/* Tables: text wraps, nothing is cut off */
.oca-table { width: 100%; border-collapse: collapse; font-size: 0.9rem; line-height: 1.45; }
.oca-table th {
  color: $muted; font-size: 0.8rem; font-weight: 600; text-align: left; vertical-align: bottom;
  padding: 0 0.75rem 0.4rem 0; border-bottom: 1px solid $border;
}
.oca-table td {
  padding: 0.6rem 0.75rem 0.6rem 0; vertical-align: top; border-bottom: 1px solid $border;
  overflow-wrap: anywhere; min-width: 7rem;
}
.oca-table th, .oca-table td.oca-word { overflow-wrap: normal; min-width: 0; }
.oca-table td.oca-num { min-width: 0; }
.oca-table th:last-child, .oca-table td:last-child { padding-right: 0; }
.oca-table .oca-num { text-align: right; padding-right: 1.5rem; }
.oca-table small { display: block; color: $muted; font-size: 0.83rem; }
"""
)


def stylesheet() -> str:
    """The complete stylesheet with tokens filled in."""
    return _CSS.substitute(
        canvas=CANVAS,
        surface=SURFACE,
        border=BORDER,
        text=TEXT,
        muted=MUTED,
        accent=ACCENT,
        bad=TONES["bad"][0],
        bad_bg=TONES["bad"][1],
    )


def apply_theme() -> None:
    """Add the stylesheet to the page. Call once per run, before anything is drawn."""
    st.html(f"<style>{stylesheet()}</style>")
