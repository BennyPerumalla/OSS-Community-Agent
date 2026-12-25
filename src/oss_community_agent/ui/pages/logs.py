"""Logs and analytics: the audit trail, and a searchable history of every request."""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta
from typing import Any, Dict, List

import pandas as pd
import streamlit as st

from oss_community_agent.ui import charts
from oss_community_agent.ui.components import (
    Column,
    cell,
    confidence_tag,
    empty_state,
    kpis,
    label,
    page_header,
    prose,
    section,
    status_tag,
    table,
    wrapping_columns,
)
from oss_community_agent.ui.styles import CHART
from oss_community_agent.ui.utils.approval_workflow import approval_workflow
from oss_community_agent.ui.utils.helpers import escape_markdown, format_processing_time, format_timestamp

ACTION_LABELS = {
    "draft_generated": "Drafted a reply",
    "request_approved": "Approved",
    "approve": "Approved",
    "request_rejected": "Rejected",
    "reject": "Rejected",
    "post_failed": "Posting failed",
}
STATUSES = ["pending", "approved", "rejected", "processing"]
SORTS = {
    "created_at": "Date created",
    "status": "Status",
    "subreddit": "Subreddit",
    "agent_confidence": "Confidence",
    "moderation_score": "Moderation risk",
}
PAGE_SIZE = 25


def render_logs_page() -> None:
    """Render the audit trail and the searchable request history."""
    db = approval_workflow.db
    page_header("Logs & Analytics")
    audit_tab, requests_tab = st.tabs(["Audit log", "Requests & analytics"])
    with audit_tab:
        render_audit_trail(db, limit=200, download=True)
    with requests_tab:
        _render_filters(db.get_requests_by_filter({"limit": 1000}))
        requests = _filtered_requests(db)
        if not requests:
            empty_state("No requests match", "Widen the date range or clear a filter.")
            return
        _render_summary(requests)
        _render_charts(requests)
        _render_request_log(requests)


# ------------------------------------------------------------------ audit log


def _describe_action(action: Dict[str, Any]) -> str:
    """Summarise the recorded details of one audit entry."""
    data = json.loads(action["action_data"] or "{}")
    kind = action["action_type"]
    if kind == "draft_generated":
        parts = [f"{(data.get('confidence') or 0) * 100:.0f}% confidence"]
        if data.get("sources"):
            parts.append(f"from {data['sources'][0]}")
        if data.get("flags"):
            parts.append(f"{len(data['flags'])} moderation flag(s)")
        return ", ".join(parts)
    if kind in ("request_approved", "approve"):
        posted = "posted to Reddit" if data.get("posted") else "simulated, not posted"
        return ("edited first, " if data.get("edited") else "") + posted
    return data.get("feedback") or data.get("reason") or data.get("error") or ""


def render_audit_trail(db: Any, limit: int = 50, download: bool = False) -> None:
    """Render recorded actions, newest first."""
    actions = db.get_user_actions(limit=limit)
    if not actions:
        empty_state("No activity yet", "Run a sample question from the Dashboard to create the first entry.")
        return
    entries = [
        {
            "When (UTC)": action["timestamp"],
            "Action": ACTION_LABELS.get(action["action_type"], action["action_type"]),
            "By": action["user_id"],
            "Question": action["post_title"] or "",
            "Details": _describe_action(action),
        }
        for action in actions
    ]
    table(
        [Column("When (UTC)", "word"), Column("Action", "word"), Column("By", "word"), Column("Question"), Column("Details")],
        [
            [cell(*str(entry["When (UTC)"]).replace("-", "\u2011").split(" ", 1)), *(cell(value or "") for value in list(entry.values())[1:])]
            for entry in entries
        ],
    )
    if download:
        csv = pd.DataFrame(entries).to_csv(index=False)
        st.download_button("Download audit log as CSV", csv, "audit-log.csv", "text/csv")


# ------------------------------------------------------------- request history


def _render_filters(known: List[Dict[str, Any]]) -> None:
    search, status, dates = wrapping_columns("filters_logs", 3)
    search.text_input("Search questions", placeholder="Words in the title or body", key="search_term")
    status.multiselect("Status", STATUSES, key="status_filter", format_func=str.capitalize, placeholder="Any")
    today = datetime.now().date()
    dates.date_input("Dates", value=(today - timedelta(days=30), today), key="date_range")
    with st.expander("More filters", type="compact"):
        subreddit, author, confidence, risk = wrapping_columns("filters_more", 4)
        subreddit.multiselect(
            "Subreddit", sorted({r["subreddit"] for r in known if r["subreddit"]}), key="subreddit_filter", placeholder="Any"
        )
        author.multiselect(
            "Author", sorted({r["post_author"] for r in known if r.get("post_author")}), key="author_filter", placeholder="Any"
        )
        confidence.slider("Confidence", 0.0, 1.0, (0.0, 1.0), 0.1, key="confidence_range")
        risk.slider("Highest moderation risk", 0.0, 1.0, 1.0, 0.1, key="moderation_threshold")


def _filtered_requests(db: Any) -> List[Dict[str, Any]]:
    """Apply every filter to the stored requests."""
    state = st.session_state
    query: Dict[str, Any] = {"limit": 5000}
    if len(state.get("date_range", ())) == 2:
        first, last = state.date_range
        query["date_from"] = first.strftime("%Y-%m-%d")
        query["date_to"] = (last + timedelta(days=1)).strftime("%Y-%m-%d")  # include the whole last day

    low, high = state.get("confidence_range", (0.0, 1.0))
    words = state.get("search_term", "").lower()
    return [
        request
        for request in db.get_requests_by_filter(query)
        if (not state.get("status_filter") or request["status"] in state.status_filter)
        and (not state.get("subreddit_filter") or request["subreddit"] in state.subreddit_filter)
        and (not state.get("author_filter") or request.get("post_author") in state.author_filter)
        and low <= (request.get("agent_confidence") or 0) <= high
        and (request.get("moderation_score") or 0) <= state.get("moderation_threshold", 1.0)
        and words in f"{request.get('post_title') or ''} {request.get('post_content') or ''}".lower()
    ]


def _render_summary(requests: List[Dict[str, Any]]) -> None:
    count = Counter(request["status"] for request in requests)
    average = sum(request.get("agent_confidence") or 0 for request in requests) / len(requests)
    kpis(
        [
            ("Requests", f"{len(requests):,}", ""),
            ("Approved", f"{count['approved']:,}", ""),
            ("Rejected", f"{count['rejected']:,}", ""),
            ("Pending", f"{count['pending']:,}", ""),
            ("Avg confidence", f"{average * 100:.0f}%", ""),
        ]
    )


def _render_charts(requests: List[Dict[str, Any]]) -> None:
    frame = pd.DataFrame(requests)
    frame["date"] = pd.to_datetime(frame["created_at"]).dt.date
    daily = (
        frame.groupby("date")["status"]
        .agg(
            total_requests="count",
            approved=lambda statuses: (statuses == "approved").sum(),
            rejected=lambda statuses: (statuses == "rejected").sum(),
        )
        .reset_index()
    )
    statuses = {status.capitalize(): total for status, total in Counter(frame["status"]).items()}
    colours = {status.capitalize(): colour for status, colour in CHART.items()}
    subreddits = {f"r/{name}": total for name, total in Counter(frame["subreddit"]).most_common(10)}

    left, right = wrapping_columns("charts_time", 2, gap="large")
    with left:
        section("Requests per day")
        st.plotly_chart(charts.daily_status(daily, days=14), width="stretch")
    with right:
        section("Approval rate per day")
        st.plotly_chart(charts.approval_rate(daily), width="stretch")
    left, right = wrapping_columns("charts_spread", 2, gap="large")
    with left:
        section("Confidence")
        scores = [request.get("agent_confidence") or 0 for request in requests]
        st.plotly_chart(charts.confidence_histogram(scores), width="stretch")
    with right:
        section("Status")
        st.plotly_chart(charts.ranked_bars(statuses, colours), width="stretch")
    section("Most active subreddits")
    st.plotly_chart(charts.ranked_bars(subreddits), width="stretch")


def _render_request_log(requests: List[Dict[str, Any]]) -> None:
    section("Request log")
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    with st.container(horizontal=True, vertical_alignment="bottom"):
        sort_by = st.selectbox("Sort by", list(SORTS), format_func=SORTS.get, width=190)
        pages = -(-len(requests) // PAGE_SIZE)
        page = st.selectbox(f"Page, of {pages}", range(1, pages + 1), width=110) if pages > 1 else 1
        descending = st.checkbox("Descending", value=True)
        csv = pd.DataFrame(requests).to_csv(index=False)
        st.download_button("Download CSV", csv, f"agent_requests_{stamp}.csv", "text/csv")
        exported = json.dumps(requests, indent=2, default=str)
        st.download_button("Download JSON", exported, f"agent_requests_{stamp}.json", "application/json")

    # Sort everything before cutting it into pages, so page 1 really holds the first results.
    ordered = sorted(requests, key=lambda r: (r.get(sort_by) is not None, r.get(sort_by) or 0), reverse=descending)
    log = st.container(gap="xsmall")
    for request in ordered[(page - 1) * PAGE_SIZE : page * PAGE_SIZE]:
        title = escape_markdown(request["post_title"] or "Untitled")
        with log.expander(f"{title} \u00b7 {request['status']} \u00b7 {format_timestamp(request['created_at']).lower()}"):
            _render_request_details(request)


def _render_request_details(request: Dict[str, Any]) -> None:
    rows = [
        ("Status", status_tag(request["status"])),
        ("Confidence", confidence_tag(request.get("agent_confidence"))),
        ("Moderation risk", cell(f"{(request.get('moderation_score') or 0) * 100:.0f}%")),
        ("Asked by", cell(f"u/{request.get('post_author') or 'unknown'} in r/{request['subreddit']}")),
        ("Created (UTC)", cell(request["created_at"])),
    ]
    if request.get("processing_time") is not None:
        rows.append(("Draft time", cell(format_processing_time(request["processing_time"]))))
    if request.get("human_feedback"):
        rows.append(("Feedback", cell(request["human_feedback"])))
    rows.append(("Request ID", cell(request["id"])))
    table([Column("Field", "word"), Column("Value")], [(cell(name), value) for name, value in rows])

    if (request.get("post_url") or "").startswith("https://"):
        st.link_button("View on Reddit", request["post_url"], type="tertiary", size="small")
    if request["status"] == "pending":
        st.caption("Waiting in the Approval Queue.")
    texts = [("Question", "post_content"), ("Draft", "drafted_reply")]
    if request.get("final_reply") and request["final_reply"] != request.get("drafted_reply"):
        texts.append(("Approved text (edited)", "final_reply"))
    for name, field in texts:
        if request.get(field):
            label(name)
            prose(request[field])
