"""Background polling of monitored subreddits into the approval queue."""

from __future__ import annotations

import atexit
import logging
from typing import Any, Dict, List

from apscheduler.schedulers.background import BackgroundScheduler

from oss_community_agent.config import reddit_configured
from oss_community_agent.ui.utils.approval_workflow import approval_workflow
from oss_community_agent.ui.utils.reddit_client import get_unanswered_posts

logger = logging.getLogger(__name__)
_scheduler = BackgroundScheduler(daemon=True)


def ingest_unanswered_queries(subreddit: str, keywords: str = "", limit: int = 5) -> List[Dict[str, Any]]:
    """Draft replies for unanswered posts and queue them for approval. Nothing is posted."""
    queued = []
    for post in get_unanswered_posts(subreddit, keywords, limit):
        if approval_workflow.db.request_exists_by_post_id(post["id"]):
            continue
        result = approval_workflow.process_reddit_query(post)
        if result["success"]:
            queued.append(result)
        else:
            logger.warning("Skipped post %s: %s", post["id"], result["error"])
    return queued


def sync_schedule(subreddits: List[str], minutes: int = 15) -> bool:
    """Poll exactly these subreddits. Returns True when polling is active."""
    active = subreddits if reddit_configured() else []
    wanted = {f"fetch_{name}": name for name in active}
    for job in _scheduler.get_jobs():
        if job.id not in wanted:
            job.remove()
    for job_id, name in wanted.items():
        if _scheduler.get_job(job_id) is None:
            _scheduler.add_job(ingest_unanswered_queries, "interval", minutes=minutes, args=[name], id=job_id)
    if wanted and not _scheduler.running:
        _scheduler.start()
        atexit.register(lambda: _scheduler.running and _scheduler.shutdown(wait=False))
    return bool(wanted)
