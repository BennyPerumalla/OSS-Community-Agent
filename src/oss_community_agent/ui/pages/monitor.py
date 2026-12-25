"""Agent monitor: live status, on-demand subreddit scans and the audit trail."""

from __future__ import annotations

import streamlit as st

from oss_community_agent.ui.components import page_header, render_system_status
from oss_community_agent.ui.pages.logs import render_audit_trail
from oss_community_agent.ui.utils.agent_integration import agent_integration
from oss_community_agent.ui.utils.approval_workflow import approval_workflow
from oss_community_agent.ui.utils.scheduler import ingest_unanswered_queries


def render_monitor_page() -> None:
    """Render the monitoring page."""
    page_header("Agent Monitor", "What the agent is connected to, and what it has done")
    health = agent_integration.get_agent_health()
    render_system_status(health)

    columns = st.columns(4)
    columns[0].metric("App uptime", health["uptime"], border=True)
    columns[1].metric("App memory", f"{health['memory_mb']} MB", border=True)
    columns[2].metric("Database size", f"{health['database_bytes'] / 1024:.0f} KB", border=True)
    columns[3].metric("Questions processed", health["stats"]["total"], border=True)

    st.subheader("Scan a subreddit")
    if health["reddit_configured"]:
        with st.form("scan"):
            name_column, keyword_column = st.columns(2)
            subreddit = name_column.text_input("Subreddit", placeholder="learnpython")
            keywords = keyword_column.text_input("Keywords (optional)")
            submitted = st.form_submit_button("Find unanswered posts", type="primary")
        if submitted and subreddit.strip():
            try:
                with st.spinner("Reading Reddit and drafting replies\u2026"):
                    queued = ingest_unanswered_queries(subreddit.strip().removeprefix("r/"), keywords.strip())
                st.success(f"Added {len(queued)} drafted replies to the Approval Queue.")
            except Exception as error:  # noqa: BLE001 - show Reddit's reason to the maintainer
                st.error(f"Reddit scan failed: {error}")
    else:
        st.info("Add Reddit credentials in Settings to scan subreddits. Sample questions work without them.")

    st.subheader("Recent activity")
    render_audit_trail(approval_workflow.db, limit=20)
