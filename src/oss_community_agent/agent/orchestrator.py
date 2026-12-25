"""Agent entry point: find questions, draft replies and queue them for a maintainer.

The steps live in ApprovalWorkflow, so the CLI, the scheduler and the dashboard all
behave the same way. The agent never posts. Posting happens only when a person
approves a reply in the Approval Queue.

    python -m oss_community_agent.agent.orchestrator --mode demo
    python -m oss_community_agent.agent.orchestrator --query "install" --subreddit learnpython
"""

from __future__ import annotations

import argparse
import json
import logging
import time
import uuid
from typing import Any, Dict, Optional

from oss_community_agent.config import is_dry_run, reddit_configured
from oss_community_agent.demo import SAMPLE_QUESTIONS
from oss_community_agent.tools.reddit import RedditTool
from oss_community_agent.ui.utils.approval_workflow import approval_workflow

logger = logging.getLogger(__name__)


def get_reddit_tool() -> RedditTool:
    """Return the configured Reddit tool, or explain what is missing."""
    tool = approval_workflow._get_reddit_tool()
    if tool is None:
        raise ValueError("Reddit API credentials are not configured. Set the REDDIT_* values in .env.")
    return tool


def run_oss_agent(
    query: str, subreddit: str, submission_id: Optional[str] = None, limit: int = 5
) -> Dict[str, Any]:
    """Search a subreddit once and queue a drafted reply for each new question.

    When submission_id is given, only that post is processed if the search finds it.
    """
    run_id = str(uuid.uuid4())
    started = time.time()
    try:
        posts = get_reddit_tool().search_questions(subreddit_name=subreddit, keywords=query, limit=limit)
        if submission_id:
            posts = [post for post in posts if post["id"] == submission_id]
        queued, skipped = [], []
        for post in posts:
            result = approval_workflow.process_reddit_query({**post, "subreddit": subreddit})
            if result["success"]:
                queued.append(
                    {"request_id": result["request_id"], "title": post["title"], "confidence": result["confidence"]}
                )
            else:
                skipped.append({"title": post["title"], "reason": result["error"]})
    except Exception as error:  # noqa: BLE001 - callers receive a status, not a traceback
        logger.error("Agent run failed: %s", error)
        return {"status": "failed", "run_id": run_id, "error": str(error)}
    return {
        "status": "completed",
        "run_id": run_id,
        "dry_run": is_dry_run(),
        "posts_found": len(posts),
        "processed_requests": queued,
        "skipped": skipped,
        "pending_approvals": approval_workflow.get_request_stats()["pending"],
        "total_duration_sec": round(time.time() - started, 2),
    }


def run_demo() -> Dict[str, Any]:
    """Queue every sample question. Needs no credentials and never posts."""
    results = [approval_workflow.process_sample_question(sample.key) for sample in SAMPLE_QUESTIONS]
    failed = [result["error"] for result in results if not result["success"]]
    return {
        "status": "failed" if failed else "completed",
        "errors": failed,
        "queued": [
            {**result["triage"], "confidence": result["confidence"], "request_id": result["request_id"]}
            for result in results
            if result["success"]
        ],
    }


def get_agent_status() -> Dict[str, Any]:
    """Summarise configuration and queue state."""
    return {
        "dry_run_mode": is_dry_run(),
        "reddit_configured": reddit_configured(),
        "documentation": approval_workflow.get_rag_tool().index_info(),
        "request_stats": approval_workflow.get_request_stats(),
    }


def main() -> int:
    """Command-line interface."""
    parser = argparse.ArgumentParser(description="OSS Community Agent")
    parser.add_argument("--mode", choices=["single", "monitor", "status", "demo"], default="single")
    parser.add_argument("--query", default="help", help="Words to search for")
    parser.add_argument("--subreddit", default="learnpython", help="Subreddit to search")
    parser.add_argument("--duration", type=int, default=60, help="Minutes to keep monitoring")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING)

    if args.mode == "status":
        print(json.dumps(get_agent_status(), indent=2))
        return 0
    if args.mode == "demo":
        result = run_demo()
    else:
        result = run_oss_agent(args.query, args.subreddit)
        deadline = time.time() + args.duration * 60
        while args.mode == "monitor" and time.time() + 300 < deadline:
            print(json.dumps(result, indent=2))
            time.sleep(300)
            result = run_oss_agent(args.query, args.subreddit)
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
