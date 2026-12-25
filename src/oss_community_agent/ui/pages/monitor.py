"""Agent monitor: live status, on-demand subreddit scans and the audit trail."""

from __future__ import annotations

import streamlit as st

from oss_community_agent.ui.components import empty_state, kpis, page_header, section, system_status, wrapping_columns
from oss_community_agent.ui.pages.logs import render_audit_trail
from oss_community_agent.ui.utils.agent_integration import agent_integration
from oss_community_agent.ui.utils.approval_workflow import approval_workflow
from oss_community_agent.ui.utils.scheduler import ingest_unanswered_queries


def render_monitor_page() -> None:
    """Render the monitoring page."""
    page_header("Agent Monitor")
    health = agent_integration.get_agent_health()
    system_status(health)

    kpis(
        [
            ("Uptime", health["uptime"], "h:mm:ss"),
            ("Memory", f"{health['memory_mb']:,} MB", "this app"),
            ("Database", f"{health['database_bytes'] / 1024:,.0f} KB", "on disk"),
            ("Processed", f"{health['stats']['total']:,}", "questions, all time"),
        ]
    )

    section("Scan a subreddit")
    if health["reddit_configured"]:
        with st.form("scan", border=False):
            name_column, keyword_column = wrapping_columns("scan", 2)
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
        empty_state("Reddit isn't set up", "Add credentials in Settings to scan. Sample questions work without them.")

    section("Recent activity")
    render_audit_trail(approval_workflow.db, limit=20)
