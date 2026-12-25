"""Approval queue: pick a question, check the evidence, then approve, edit or reject the draft."""

from __future__ import annotations

from typing import Any, Dict, List

import streamlit as st

from oss_community_agent.config import confidence_band, is_dry_run
from oss_community_agent.tools.triage import INTENTS, URGENCIES
from oss_community_agent.ui.components import (
    cell,
    confidence_tag,
    empty_state,
    label,
    notice,
    page_header,
    prose,
    request_tags,
    show_tags,
    wrapping_columns,
)
from oss_community_agent.ui.utils.approval_workflow import approval_workflow
from oss_community_agent.ui.utils.helpers import (
    escape_markdown,
    format_processing_time,
    format_timestamp,
    go_to,
    parse_citations,
    parse_json_list,
)

PAGE_SIZE = 10
SORTS = {
    "Most urgent": (lambda r: r.get("priority") or 0, True),
    "Newest": (lambda r: r["created_at"], True),
    "Oldest": (lambda r: r["created_at"], False),
    "Lowest confidence": (lambda r: r.get("agent_confidence") or 0, False),
    "Highest confidence": (lambda r: r.get("agent_confidence") or 0, True),
}


def render_approval_page() -> None:
    """Render the approval queue."""
    page_header("Approval Queue")
    if not is_dry_run():
        notice("Live posting is on. Approving a reply posts it to Reddit.", "bad")

    flash = st.session_state.pop("approval_flash", None)
    if flash:
        st.success(flash)

    pending = approval_workflow.get_pending_requests()
    if not pending:
        empty_state(
            "Nothing to review",
            "Drafts wait here until you decide. To see how a review works, run a sample question from the Dashboard.",
        )
        st.button("Open Dashboard", on_click=go_to, args=("dashboard",))
        return

    visible = _filter_controls(pending) if len(pending) > 1 else pending
    if not visible:
        empty_state("No matches", f"{len(pending)} replies are waiting, but none match these filters.")
        return
    if len(pending) == 1:
        _render_request(visible[0])
        return
    queue_column, review_column = wrapping_columns("queue", [2, 5], gap="medium")
    with queue_column:
        selected = _select_request(visible, len(pending))
    with review_column:
        _render_request(selected)


def _filter_controls(pending: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    sort_column, intent_column, urgency_column, confidence_column = wrapping_columns("filters_queue", 4)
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


def _select_request(visible: List[Dict[str, Any]], waiting: int) -> Dict[str, Any]:
    """List the queue and return the selected request, which is the first one after each decision."""
    shown = {request["id"]: request for request in visible[:PAGE_SIZE]}
    if st.session_state.get("queue_selection") not in shown:
        st.session_state.queue_selection = next(iter(shown))

    def summary(request: Dict[str, Any]) -> str:
        urgency = (request.get("urgency") or "").capitalize()
        urgency = f":red[**{urgency}**]" if urgency in ("Critical", "High") else urgency
        confidence = f"{(request.get('agent_confidence') or 0) * 100:.0f}%"
        return " \u00b7 ".join(part for part in (urgency, request.get("intent"), confidence) if part)

    label(f"{len(shown)} of {waiting} waiting")
    chosen = st.radio(
        "Waiting replies",
        list(shown),
        key="queue_selection",
        format_func=lambda request_id: escape_markdown(shown[request_id]["post_title"] or "Untitled"),
        captions=[summary(request) for request in shown.values()],
        label_visibility="collapsed",
    )
    return shown[chosen]


def _render_request(request: Dict[str, Any]) -> None:
    label("Incoming question")
    title = cell(request["post_title"] or "Untitled")
    st.html(f'<h2 class="oca-title">{title}</h2>')
    show_tags(request_tags(request))
    if request.get("post_content"):
        prose(request["post_content"])
    origin = "sample question" if request.get("is_demo") else f"r/{request['subreddit']}"
    with st.container(horizontal=True, vertical_alignment="center"):
        st.caption(
            escape_markdown(f"u/{request.get('post_author') or 'unknown'}, {origin}, ")
            + format_timestamp(request["created_at"]).lower()
        )
        if (request.get("post_url") or "").startswith("https://"):
            st.link_button("View original post", request["post_url"], type="tertiary", size="small")

    for flag in parse_json_list(request.get("moderation_flags")):
        message = flag.get("message", "Flagged") if isinstance(flag, dict) else str(flag)
        secret = isinstance(flag, dict) and flag.get("type") == "secret"
        notice(message, "bad" if secret else "warn")

    draft_column, source_column = wrapping_columns("review", [3, 2], gap="medium")
    with draft_column:
        _render_draft(request)
    with source_column, st.container(key=f"sources_{request['id']}", gap="small"):
        _render_sources(request)


def _render_draft(request: Dict[str, Any]) -> None:
    request_id = request["id"]
    drafted = request.get("drafted_reply") or ""
    label("Drafted reply (editable)")
    reply = st.text_area(
        "Drafted reply",
        value=drafted,
        height=280,
        key=f"reply_{request_id}",
        label_visibility="collapsed",
        persist_state="session",  # keep unfinished edits while other questions are open
    )
    edited = reply.strip() != drafted.strip()
    details = [f"Drafted by: {request.get('draft_source') or 'unknown'}"]
    if request.get("processing_time") is not None:
        details.append(format_processing_time(request["processing_time"]))
    # Always one line, so the buttons below don't move while someone is reaching for them.
    st.caption("Edited by you, not approved yet" if edited else escape_markdown(", ".join(details)))
    _render_actions(request, reply, edited)


def _render_sources(request: Dict[str, Any]) -> None:
    citations = parse_citations(request.get("citations"))
    low = confidence_band(request.get("agent_confidence")) == "low"
    label("Closest docs, weak match" if low else "Sources")
    show_tags(confidence_tag(request.get("agent_confidence"), " of the question covered"))
    if not citations:
        st.caption("No supporting documentation was found. Check this reply carefully.")
        return
    for position, citation in enumerate(citations):
        if "content" not in citation:  # rows created before sources were stored with excerpts
            st.caption(escape_markdown(citation.get("title") or "Unknown source"))
            continue
        lines = f"lines {citation['start_line']}\u2013{citation['end_line']}"
        with st.expander(f"{citation['file']}, {lines}", expanded=position == 0 and not low):
            st.caption(f"{escape_markdown(citation['section'])}, match {citation['score']:.2f}")
            st.code(citation["content"], language=None, wrap_lines=True)


def _render_actions(request: Dict[str, Any], reply: str, edited: bool) -> None:
    """One bar with every decision.

    Labels, styles and order never react to typing. Leaving the text box reruns the page, and a
    button that changed at that moment would swallow the click that caused it.
    """
    request_id = request["id"]
    simulated = is_dry_run() or request.get("is_demo")
    with st.container(horizontal=True, key=f"actions_{request_id}", gap="small"):
        approve = st.button("Approve" if simulated else "Approve & Post", key=f"approve_{request_id}", type="primary")
        edit_approve = st.button(
            "Edit & Approve" if simulated else "Edit, Approve & Post", key=f"edit_approve_{request_id}"
        )
        with st.popover("Reject", key=f"reject_menu_{request_id}"):
            reason = st.text_input("What was wrong? (optional)", key=f"reason_{request_id}")
            if st.button("Reject reply", key=f"reject_{request_id}", width="stretch"):
                _reject(request_id, reason)
    if edit_approve and not edited:
        notice("The reply hasn't changed. Edit it above first, or choose Approve to accept it as drafted.", "warn")
    elif approve or edit_approve:
        _approve(request_id, reply)
    st.caption(
        "Approves the text exactly as shown. "
        + ("Simulated: nothing is sent to Reddit." if simulated else "It is posted to Reddit straight away.")
    )


def _approve(request_id: str, reply: str) -> None:
    result = approval_workflow.approve_request(request_id, edited_reply=reply)
    if not result["success"]:
        st.error(result["error"])
        return
    action = "Posted to Reddit" if result["reddit_posted"] else result["message"]
    _finish(f"Approved. {action}." + (" Your edit was saved in the audit log." if result["edited"] else ""))


def _reject(request_id: str, reason: str) -> None:
    result = approval_workflow.reject_request(request_id, reason)
    if not result["success"]:
        st.error(result["error"])
        return
    _finish("Rejected, and added to the Missing Docs Report.")


def _finish(message: str) -> None:
    st.session_state.approval_flash = message
    st.session_state.pop("focus_request", None)
    st.rerun()
