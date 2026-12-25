"""Approval queue: check the evidence, then approve, edit or reject each draft."""

from __future__ import annotations

import html
import json
from typing import Any, Dict, List

import streamlit as st

from oss_community_agent.config import confidence_band, is_dry_run
from oss_community_agent.tools.triage import INTENTS, URGENCIES
from oss_community_agent.ui.components import page_header, request_badges
from oss_community_agent.ui.utils.approval_workflow import approval_workflow
from oss_community_agent.ui.utils.helpers import format_processing_time, format_timestamp, parse_citations

PAGE_SIZE = 10
SORTS = {
    "Most urgent first": (lambda r: r.get("priority") or 0, True),
    "Newest first": (lambda r: r["created_at"], True),
    "Oldest first": (lambda r: r["created_at"], False),
    "Lowest confidence first": (lambda r: r.get("agent_confidence") or 0, False),
    "Highest confidence first": (lambda r: r.get("agent_confidence") or 0, True),
}


def render_approval_page() -> None:
    """Render the approval queue."""
    page_header("Approval Queue", "Nothing is posted until you approve it")
    if is_dry_run():
        st.info("Dry run is on: approving a reply simulates posting and sends nothing to Reddit.", icon="\U0001f512")
    else:
        st.warning("Live posting is on: approving a reply posts it to Reddit.", icon="\U0001f4e1")

    flash = st.session_state.pop("approval_flash", None)
    if flash:
        getattr(st, flash["level"])(flash["message"])

    pending = approval_workflow.get_pending_requests()
    if not pending:
        st.success("The queue is empty. Run a sample question from the Dashboard to see how review works.")
        return

    visible = _filter_controls(pending)
    st.caption(f"Showing {min(len(visible), PAGE_SIZE)} of {len(pending)} waiting replies")
    for request in visible[:PAGE_SIZE]:
        _render_request(request)
    if len(visible) > PAGE_SIZE:
        st.caption("More replies appear here as you work through the queue.")


def _filter_controls(pending: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    sort_column, intent_column, urgency_column, confidence_column = st.columns(4)
    sort = sort_column.selectbox("Sort", list(SORTS))
    intent = intent_column.selectbox("Category", ["All", *INTENTS])
    urgency = urgency_column.selectbox("Urgency", ["All", *URGENCIES], format_func=str.capitalize)
    confidence = confidence_column.selectbox("Confidence", ["All", "high", "medium", "low"], format_func=str.capitalize)

    visible = [
        request
        for request in pending
        if intent in ("All", request.get("intent"))
        and urgency in ("All", request.get("urgency"))
        and confidence in ("All", confidence_band(request.get("agent_confidence")))
    ]
    key, descending = SORTS[sort]
    visible.sort(key=key, reverse=descending)

    # Bring the question someone just submitted to the top, once they arrive from the dashboard.
    focus = st.session_state.get("focus_request")
    visible.sort(key=lambda request: request["id"] != focus)
    return visible


def _render_request(request: Dict[str, Any]) -> None:
    request_id = request["id"]
    with st.container(border=True):
        st.markdown(f"#### {_plain(request['post_title'] or 'Untitled')}")
        st.markdown(request_badges(request), unsafe_allow_html=True)
        origin = "sample question" if request.get("is_demo") else f"r/{request['subreddit']}"
        details = [f"u/{request.get('post_author') or 'unknown'}", origin, format_timestamp(request["created_at"])]
        if request.get("processing_time") is not None:
            details.append(f"drafted in {format_processing_time(request['processing_time'])}")
        st.caption(" \u00b7 ".join(details))
        if (request.get("post_url") or "").startswith("https://"):
            st.link_button("View original post", request["post_url"])
        if request.get("post_content"):
            st.markdown(f'<div class="question">{html.escape(request["post_content"])}</div>', unsafe_allow_html=True)

        for flag in _load_list(request.get("moderation_flags")):
            message = flag.get("message", "Flagged") if isinstance(flag, dict) else str(flag)
            critical = isinstance(flag, dict) and flag.get("type") == "secret"
            (st.error if critical else st.warning)(message, icon="\U0001f6e1\ufe0f")

        draft_column, source_column = st.columns([3, 2])
        with draft_column:
            st.markdown("**Drafted reply**")
            if request.get("draft_source"):
                st.caption(f"Written by: {request['draft_source']}")
            reply = st.text_area(
                "Drafted reply",
                value=request.get("drafted_reply") or "",
                height=260,
                key=f"reply_{request_id}",
                label_visibility="collapsed",
            )
        with source_column:
            _render_sources(request)
        _render_actions(request, reply)


def _render_sources(request: Dict[str, Any]) -> None:
    citations = parse_citations(request.get("citations"))
    low = confidence_band(request.get("agent_confidence")) == "low"
    st.markdown("**Closest docs (weak match)**" if low else "**Sources**")
    if not citations:
        st.caption("No supporting documentation was found. Check this reply carefully.")
        return
    for position, citation in enumerate(citations):
        if "content" not in citation:  # rows created before sources were stored with excerpts
            st.caption(citation.get("title") or "Unknown source")
            continue
        lines = f"lines {citation['start_line']}\u2013{citation['end_line']}"
        with st.expander(f"{citation['file']}, {lines}", expanded=position == 0 and not low):
            st.caption(f"{citation['section']} \u00b7 match {citation['score']:.2f}")
            st.code(citation["content"], language="markdown", wrap_lines=True)


def _render_actions(request: Dict[str, Any], reply: str) -> None:
    request_id = request["id"]
    simulated = is_dry_run() or request.get("is_demo")
    edited = reply.strip() != (request.get("drafted_reply") or "").strip()
    label = ("Approve edited reply" if edited else "Approve") + (" (simulated)" if simulated else " and post to Reddit")

    approve, reject, _ = st.columns([2, 1, 2])
    if approve.button(label, key=f"approve_{request_id}", type="primary", width="stretch"):
        result = approval_workflow.approve_request(request_id, edited_reply=reply)
        if result["success"]:
            action = "Posted to Reddit" if result["reddit_posted"] else result["message"]
            note = " Your edit was saved in the audit log." if result["edited"] else ""
            _finish("success", f"Approved. {action}.{note}")
        else:
            st.error(result["error"])
    with reject.popover("Reject", width="stretch"):
        reason = st.text_input("What was wrong? (optional)", key=f"reason_{request_id}")
        if st.button("Reject reply", key=f"reject_{request_id}", width="stretch"):
            result = approval_workflow.reject_request(request_id, reason)
            if result["success"]:
                _finish("success", "Rejected, and added to the Missing Docs Report.")
            else:
                st.error(result["error"])


def _finish(level: str, message: str) -> None:
    st.session_state.approval_flash = {"level": level, "message": message}
    st.session_state.pop("focus_request", None)
    st.rerun()


def _load_list(value: Any) -> List[Any]:
    try:
        parsed = json.loads(value) if value else []
    except ValueError:
        return []
    return parsed if isinstance(parsed, list) else []


def _plain(text: str) -> str:
    """Escape Markdown so a post title can't inject formatting, links or images."""
    return "".join(f"\\{c}" if c in "\\`*_{}[]<>()#+-.!|$~:" else c for c in text.replace("\n", " "))
