"""Live status of the agent, for the dashboard, sidebar and monitor pages.

Everything reported here is measured. Unknown values are reported as unknown.
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any, Dict

import psutil

from oss_community_agent.config import get_secret, is_dry_run, reddit_configured
from oss_community_agent.ui.utils.approval_workflow import ApprovalWorkflow, approval_workflow


class AgentIntegration:
    """Reads the state of the workflow and its dependencies."""

    def __init__(self, workflow: ApprovalWorkflow) -> None:
        self.workflow = workflow
        self.started_at = datetime.now()

    def get_agent_health(self) -> Dict[str, Any]:
        """Collect configuration, index, database and process status."""
        index = self.workflow.get_rag_tool().index_info()
        database_path = self.workflow.db.db_path
        return {
            "uptime": str(datetime.now() - self.started_at).split(".")[0],
            "dry_run": is_dry_run(),
            "reddit_configured": reddit_configured(),
            "llm": index["llm"],
            "index": index,
            "chroma_cloud": bool(get_secret("CHROMA_HOST") and get_secret("CHROMA_API_KEY")),
            "database_path": database_path,
            "database_bytes": os.path.getsize(database_path),
            "stats": self.workflow.get_request_stats(),
            "memory_mb": round(psutil.Process().memory_info().rss / 1024 / 1024),
        }


agent_integration = AgentIntegration(approval_workflow)
