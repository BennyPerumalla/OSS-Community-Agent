"""Session defaults and plain-text formatting. HTML and colours live in `components` and `styles`."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List

import streamlit as st


def init_session_state() -> None:
    """Set the values the app expects on first load."""
    st.session_state.setdefault("current_page", "dashboard")


def go_to(page: str) -> None:
    """Button callback that opens another page."""
    st.session_state.current_page = page


def format_timestamp(timestamp: Any) -> str:
    """Describe a stored timestamp relative to now. SQLite stores naive UTC times."""
    try:
        moment = datetime.fromisoformat(timestamp) if isinstance(timestamp, str) else timestamp
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        seconds = max(0, int((datetime.now(timezone.utc) - moment).total_seconds()))
    except (AttributeError, TypeError, ValueError):
        return "Unknown"
    for size, unit in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if seconds >= size:
            count = seconds // size
            return f"{count} {unit}{'s' if count != 1 else ''} ago"
    return "Just now"


def format_processing_time(seconds: float | None) -> str:
    """Describe a duration, from milliseconds to minutes."""
    if seconds is None:
        return "\u2013"
    if seconds < 1:
        return f"{seconds * 1000:.0f} ms"
    if seconds < 60:
        return f"{seconds:.1f} s"
    return f"{seconds // 60:.0f} min {seconds % 60:.0f} s"


def escape_markdown(text: str) -> str:
    """Escape Markdown so a post title in a widget label can't inject formatting, links or images."""
    # Bare URLs and emails are linked after escapes are resolved, so only an invisible word joiner stops that.
    text = re.sub(r"(?i)(https?:(?=//)|www(?=\.)|@)", "\\1\u2060", text.replace("\n", " "))
    return "".join(f"\\{c}" if c in "\\`*_{}[]<>()#+-.!|$~:" else c for c in text)


def parse_json_list(value: Any) -> List[Any]:
    """Parse a stored JSON list, treating anything else as empty."""
    try:
        parsed = json.loads(value) if value else []
    except (TypeError, ValueError):
        return []
    return parsed if isinstance(parsed, list) else []


def parse_citations(citations_json: Any) -> List[Dict[str, Any]]:
    """Parse stored citations. Older rows were JSON-encoded twice, so unwrap both layers."""
    value = citations_json
    for _ in range(2):
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except ValueError:
                return []
    return [c for c in value if isinstance(c, dict)] if isinstance(value, list) else []
