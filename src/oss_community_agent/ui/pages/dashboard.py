"""Dashboard: try the workflow, see real metrics, and find missing documentation."""

from __future__ import annotations

import html

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from oss_community_agent.demo import SAMPLE_QUESTIONS, SAMPLES_BY_KEY
from oss_community_agent.doc_gaps import REASONS, build_report, to_markdown
from oss_community_agent.ui.components import badge, page_header, render_system_status, request_badges
from oss_community_agent.ui.utils.agent_integration import agent_integration
from oss_community_agent.ui.utils.approval_workflow import approval_workflow
from oss_community_agent.ui.utils.helpers import create_status_badge, format_timestamp, get_chart_colors


def render_dashboard() -> None:
    """Render the main dashboard page."""
    db = approval_workflow.db
    page_header("OSS Community Agent", "Doc-grounded support drafts, with a maintainer's sign-off on every reply")

    _render_sample_question()
    _render_metrics(db.get_analytics_overview())
    _render_missing_docs(db.get_doc_gaps())
    _render_activity(db)

    st.subheader("System status")
    render_system_status(agent_integration.get_agent_health())


def _render_sample_question() -> None:
    with st.container(border=True):
        st.subheader("\U0001f9ea Try it now")
        st.caption("Runs the real workflow on a sample question. No API keys needed, and nothing is ever posted.")
        choice, action = st.columns([3, 1], vertical_alignment="bottom")
        key = choice.selectbox(
            "Sample question",
            options=[sample.key for sample in SAMPLE_QUESTIONS],
            format_func=lambda k: f"{SAMPLES_BY_KEY[k].label}: {SAMPLES_BY_KEY[k].title}",
        )
        if action.button("Try with Sample Question", type="primary", width="stretch"):
            with st.spinner("Searching the docs and drafting a reply\u2026"):
                st.session_state.sample_result = approval_workflow.process_sample_question(key)

        result = st.session_state.get("sample_result")
        if not result:
            return
        if not result["success"]:
            st.error(f"The sample question could not be processed: {result['error']}")
            return

        request = approval_workflow.db.get_request_by_id(result["request_id"]) or {}
        if request.get("status") != "pending":
            return
        total = sum(stage["ms"] for stage in result["stages"])
        st.success(f"Drafted in {total / 1000:.1f}s and waiting for your approval.")
        st.markdown(request_badges(request), unsafe_allow_html=True)
        for column, stage in zip(st.columns(len(result["stages"])), result["stages"]):
            column.markdown(f"**{stage['name']}**")
            column.caption(stage["detail"])
        if st.button("Review in Approval Queue \u2192", type="primary"):
            st.session_state.current_page = "approval"
            st.session_state.focus_request = result["request_id"]
            st.rerun()


def _render_metrics(overview: dict) -> None:
    columns = st.columns(4)
    columns[0].metric("Waiting for review", overview["pending_requests"], border=True)
    columns[1].metric("Questions today", overview["total_today"], border=True)
    decided = overview["decided"]
    columns[2].metric(
        "Approval rate (7 days)",
        f"{overview['approval_rate']:.0f}%" if decided else "\u2013",
        border=True,
        help="Approved replies as a share of replies that were approved or rejected.",
    )
    columns[3].metric(
        "Average drafting time",
        f"{overview['avg_response_time']:.1f}s" if overview["avg_response_time"] else "\u2013",
        border=True,
    )


def _render_missing_docs(gaps: list[dict]) -> None:
    st.subheader("\U0001f4da Missing Docs Report")
    st.caption("Topics where the docs didn't cover a question, or a maintainer had to reject or rewrite the draft.")
    topics = build_report(gaps)
    if not topics:
        st.info("No gaps recorded yet. Try the sample question that the docs don't answer.")
        return
    st.dataframe(
        pd.DataFrame(
            {
                "Topic": [t.label for t in topics],
                "Questions": [t.count for t in topics],
                "Avg confidence": [round(t.average_confidence * 100) for t in topics],
                "Why it was logged": ["; ".join(REASONS[r] for r in REASONS if r in t.reasons) for t in topics],
                "Example question": [next(iter(t.questions.values())) for t in topics],
                "Closest existing doc": [t.closest_doc or "\u2013" for t in topics],
            }
        ),
        hide_index=True,
        width="stretch",
        column_config={
            "Avg confidence": st.column_config.ProgressColumn(format="%d%%", min_value=0, max_value=100),
        },
    )
    st.download_button("Download as Markdown", to_markdown(topics), "missing-docs-report.md", "text/markdown")


def _render_activity(db) -> None:
    chart, recent = st.columns(2)
    with chart:
        st.subheader("Last 30 days")
        daily = pd.DataFrame(db.get_daily_stats(30))
        if daily.empty:
            st.info("No activity in the last 30 days.")
        else:
            colours = get_chart_colors()
            figure = go.Figure()
            other = daily["total_requests"] - daily["approved"] - daily["rejected"]
            for name, values, colour in (
                ("Approved", daily["approved"], colours["success"]),
                ("Rejected", daily["rejected"], colours["error"]),
                ("Waiting", other, colours["warning"]),
            ):
                figure.add_bar(x=daily["date"], y=values, name=name, marker_color=colour)
            figure.update_layout(
                barmode="stack",
                height=300,
                margin={"l": 0, "r": 0, "t": 10, "b": 0},
                xaxis={"type": "category", "categoryorder": "category ascending"},
                yaxis={"title": "Questions", "rangemode": "tozero"},
                legend={"orientation": "h", "y": 1.15},
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(figure, width="stretch")
    with recent:
        st.subheader("Recent questions")
        requests = db.get_requests_by_filter({"limit": 5})
        if not requests:
            st.info("Questions will appear here once you process one.")
        for request in requests:
            demo = badge("Sample", "violet") if request.get("is_demo") else ""
            st.markdown(
                f"{create_status_badge(request['status'])} {demo} "
                f"<b>{html.escape((request['post_title'] or 'Untitled')[:70])}</b><br>"
                f"<small>{format_timestamp(request['created_at'])}</small>",
                unsafe_allow_html=True,
            )
