"""Streamlit entry point: streamlit run src/oss_community_agent/ui/app.py"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

SRC_DIR = Path(__file__).resolve().parents[2]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from oss_community_agent.config import is_dry_run, load_env  # noqa: E402

load_env()

from oss_community_agent.ui.pages.approval import render_approval_page  # noqa: E402
from oss_community_agent.ui.pages.dashboard import render_dashboard  # noqa: E402
from oss_community_agent.ui.pages.logs import render_logs_page  # noqa: E402
from oss_community_agent.ui.pages.monitor import render_monitor_page  # noqa: E402
from oss_community_agent.ui.pages.settings import render_settings_page  # noqa: E402
from oss_community_agent.ui.utils.approval_workflow import approval_workflow  # noqa: E402
from oss_community_agent.ui.utils.helpers import init_session_state, load_css  # noqa: E402
from oss_community_agent.ui.utils.scheduler import sync_schedule  # noqa: E402

REPOSITORY = "https://github.com/BennyPerumalla/oss-community-agent"
PAGES = {
    "dashboard": ("\U0001f4ca Dashboard", render_dashboard),
    "approval": ("\u2705 Approval Queue", render_approval_page),
    "logs": ("\U0001f4cb Logs & Analytics", render_logs_page),
    "monitor": ("\U0001f50d Agent Monitor", render_monitor_page),
    "settings": ("\u2699\ufe0f Settings", render_settings_page),
}


@st.cache_resource(show_spinner="Indexing the documentation\u2026")
def _warm_up() -> bool:
    """Index the docs and start polling once per process, so the first question is fast."""
    approval_workflow.get_rag_tool()
    sync_schedule(approval_workflow.db.get_agent_settings().get("monitored_subreddits", []))
    return True


def _go_to(page: str) -> None:
    st.session_state.current_page = page


def _render_sidebar() -> None:
    st.markdown("## OSS Community Agent")
    st.caption("Doc-grounded drafts, human sign-off")
    pending = approval_workflow.get_request_stats()["pending"]
    for key, (label, _) in PAGES.items():
        active = st.session_state.current_page == key
        text = f"{label} ({pending})" if key == "approval" and pending else label
        kind = "primary" if active else "secondary"
        st.button(text, key=f"nav_{key}", width="stretch", type=kind, on_click=_go_to, args=(key,))
    st.divider()
    st.markdown("\U0001f512 **Dry run**: nothing is posted" if is_dry_run() else "\U0001f4e1 **Live posting is on**")
    st.caption(f"[Source on GitHub]({REPOSITORY})")


def main() -> None:
    """Render the selected page."""
    st.set_page_config(
        page_title="OSS Community Agent",
        page_icon="\U0001f916",
        layout="wide",
        initial_sidebar_state="expanded",
        menu_items={"Get Help": REPOSITORY, "Report a bug": f"{REPOSITORY}/issues"},
    )
    load_css(str(Path(__file__).parent / "assets" / "styles" / "main.css"))
    init_session_state()
    _warm_up()
    PAGES.get(st.session_state.current_page, PAGES["dashboard"])[1]()
    with st.sidebar:  # after the page, so the waiting count includes anything it just added
        _render_sidebar()


if __name__ == "__main__":
    main()
