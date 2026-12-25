"""Dashboard: try the workflow, see real figures, and find missing documentation."""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd
import streamlit as st

from oss_community_agent.demo import SAMPLE_QUESTIONS, SAMPLES_BY_KEY
from oss_community_agent.doc_gaps import REASONS, build_report, to_markdown
from oss_community_agent.ui import charts
from oss_community_agent.ui.components import (
    Column,
    cell,
    confidence_tag,
    empty_state,
    kpis,
    page_header,
    request_tags,
    section,
    show_tags,
    status_tag,
    steps,
    system_status,
    table,
    wrapping_columns,
)
from oss_community_agent.ui.utils.agent_integration import agent_integration
from oss_community_agent.ui.utils.approval_workflow import approval_workflow
from oss_community_agent.ui.utils.helpers import format_processing_time, format_timestamp


def render_dashboard() -> None:
    """Render the main dashboard page."""
    db = approval_workflow.db
    page_header("Dashboard")
    _render_sample_question()
    _render_figures(db.get_analytics_overview())
    _render_missing_docs(db.get_doc_gaps())
    _render_activity(db.get_daily_stats(30), db.get_requests_by_filter({"limit": 5}))
    section("System status")
    system_status(agent_integration.get_agent_health())


def _waiting_sample() -> tuple[Dict[str, Any], Dict[str, Any]] | None:
    """The last sample run and its request, while that request still needs a decision."""
    result = st.session_state.get("sample_result")
    if not result or not result["success"]:
        return None
    request = approval_workflow.db.get_request_by_id(result["request_id"]) or {}
    return (result, request) if request.get("status") == "pending" else None


def _render_sample_question() -> None:
    section("Try it now", "Pick a question and watch it go through the real workflow. No API keys, and nothing is posted.")
    waiting = _waiting_sample()
    with st.container(horizontal=True, vertical_alignment="bottom", key="sample_bar"):
        key = st.selectbox(
            "Sample question",
            options=[sample.key for sample in SAMPLE_QUESTIONS],
            format_func=lambda k: SAMPLES_BY_KEY[k].label,
            label_visibility="collapsed",
            width=330,
        )
        # Only one filled button at a time: once a draft is waiting, reviewing it is the next step.
        kind = "secondary" if waiting else "primary"
        if st.button("Try with Sample Question", type=kind, key="try_sample", wrap=True):
            with st.spinner("Searching the docs and drafting a reply\u2026"):
                st.session_state.sample_result = approval_workflow.process_sample_question(key)
            st.rerun()

    result = st.session_state.get("sample_result")
    if result and not result["success"]:
        st.error(f"The sample question could not be processed: {result['error']}")
    if not waiting:
        return
    result, request = waiting
    elapsed = format_processing_time(sum(stage["ms"] for stage in result["stages"]) / 1000)
    with st.container(border=True):
        st.html(f"<strong>{cell(request['post_title'])}</strong>")
        show_tags(request_tags(request))
        steps(result["stages"])
        with st.container(horizontal=True, vertical_alignment="center"):
            if st.button("Review in Approval Queue", type="primary", key="review_sample", wrap=True):
                st.session_state.current_page = "approval"
                st.session_state.focus_request = result["request_id"]
                st.rerun()
            st.caption(f"Drafted in {elapsed}. Waiting for your decision.")


def _render_figures(overview: Dict[str, Any]) -> None:
    decided, drafting = overview["decided"], overview["avg_response_time"]
    kpis(
        [
            ("To review", overview["pending_requests"], "waiting now"),
            ("Received", overview["total_today"], "today, UTC"),
            ("Approved", f"{overview['approval_rate']:.0f}%" if decided else "\u2013", f"of {decided} decided, 7 days"),
            ("Draft time", format_processing_time(drafting) if drafting else "\u2013", "average, 7 days"),
        ]
    )


def _render_missing_docs(gaps: List[Dict[str, Any]]) -> None:
    section("Missing Docs Report", "Questions the docs didn't cover, and drafts a maintainer rejected or rewrote.")
    topics = build_report(gaps)
    if not topics:
        empty_state("No gaps recorded", "Try the sample question that the docs don't answer to see one.")
        return
    table(
        [Column("Topic", "word"), Column("Questions", "num"), Column("Avg confidence", "word"), Column("Reason")],
        [
            (
                cell(topic.label, f"e.g. {next(iter(topic.questions.values()))}"),
                cell(topic.count),
                confidence_tag(topic.average_confidence),
                cell(
                    "; ".join(REASONS[r] for r in REASONS if r in topic.reasons),
                    f"Closest doc: {topic.closest_doc}" if topic.closest_doc else "",
                ),
            )
            for topic in topics
        ],
    )
    st.download_button("Download as Markdown", to_markdown(topics), "missing-docs-report.md", "text/markdown")


def _render_activity(daily: List[Dict[str, Any]], recent: List[Dict[str, Any]]) -> None:
    chart_column, recent_column = wrapping_columns("activity", 2, gap="large")
    with chart_column:
        section("Last 30 days")
        if daily:
            st.plotly_chart(charts.daily_status(pd.DataFrame(daily)), width="stretch")
        else:
            empty_state("No activity", "Questions from the last 30 days will be charted here.")
    with recent_column:
        section("Recent questions")
        if not recent:
            empty_state("No questions yet", "They appear here once one has been processed.")
            return
        table(
            [Column("Question", "word"), Column("Status", "word")],
            [
                (
                    cell(
                        request["post_title"] or "Untitled",
                        ("Sample, " if request.get("is_demo") else f"r/{request['subreddit']}, ")
                        + format_timestamp(request["created_at"]).lower(),
                    ),
                    status_tag(request["status"]),
                )
                for request in recent
            ],
        )
