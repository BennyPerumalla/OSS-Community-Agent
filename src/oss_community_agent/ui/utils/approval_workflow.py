"""The human-in-the-loop workflow: every question and every reply goes through here.

ingest -> redact and moderate the question -> triage -> retrieve -> draft ->
moderate the draft -> wait for a person -> post (or simulate) -> audit log
"""

from __future__ import annotations

import logging
import os
import threading
import time
import uuid
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional

from oss_community_agent.config import LOW_CONFIDENCE, get_secret, is_dry_run, load_env, reddit_configured
from oss_community_agent.demo import SAMPLES_BY_KEY
from oss_community_agent.tools.moderation import analyze_text, redact_secrets
from oss_community_agent.tools.rag import RAGTool
from oss_community_agent.tools.reddit import RedditTool
from oss_community_agent.tools.text import words
from oss_community_agent.tools.triage import triage
from oss_community_agent.ui.utils.database import DatabaseManager

logger = logging.getLogger(__name__)
load_env()

# Below this similarity an edit counts as a rewrite, which suggests a documentation gap.
REWRITE_SIMILARITY = 0.75
SECRET_WARNING = (
    "\u26a0\ufe0f It looks like your post includes a live credential. Please revoke or rotate it now, "
    "then edit it out of your post.\n\n"
)


class ApprovalWorkflow:
    """Draft replies, queue them for a person, and post only what was approved."""

    def __init__(
        self,
        db: Optional[DatabaseManager] = None,
        rag_tool: Optional[RAGTool] = None,
        reddit_tool: Optional[RedditTool] = None,
    ) -> None:
        self.db = db or DatabaseManager()
        self._rag_tool = rag_tool
        self._reddit_tool = reddit_tool
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ tools

    def get_rag_tool(self) -> RAGTool:
        """The shared RAG tool, re-indexed if the documentation has changed."""
        with self._lock:
            if self._rag_tool is None:
                self._rag_tool = RAGTool()
            else:
                self._rag_tool.refresh()
            return self._rag_tool

    def _get_reddit_tool(self) -> Optional[RedditTool]:
        if self._reddit_tool is None and reddit_configured():
            username = get_secret("REDDIT_USERNAME")
            self._reddit_tool = RedditTool(
                client_id=get_secret("REDDIT_CLIENT_ID"),
                client_secret=get_secret("REDDIT_CLIENT_SECRET"),
                username=username,
                password=get_secret("REDDIT_PASSWORD"),
                user_agent=os.getenv("USER_AGENT") or f"oss-community-agent/2.0 (by u/{username})",
            )
        return self._reddit_tool

    # ----------------------------------------------------------------- ingest

    def process_sample_question(self, key: str) -> Dict[str, Any]:
        """Run a built-in sample question. Its reply is always simulated, never posted."""
        sample = SAMPLES_BY_KEY[key]
        return self.process_reddit_query(
            {
                "id": f"demo_{uuid.uuid4().hex[:10]}",
                "title": sample.title,
                "selftext": sample.body,
                "author": sample.author,
                "subreddit": "sample",
                "url": "",
            },
            is_demo=True,
        )

    def process_reddit_query(self, post_data: Dict[str, Any], *, is_demo: bool = False) -> Dict[str, Any]:
        """Take one question from ingestion to the approval queue."""
        result: Dict[str, Any] = {
            "success": False,
            "request_id": None,
            "error": None,
            "drafted_reply": None,
            "moderation_flags": [],
            "confidence": 0.0,
            "stages": [],
        }
        started = time.perf_counter()
        last = started

        def stage(name: str, detail: str) -> None:
            nonlocal last
            now = time.perf_counter()
            result["stages"].append({"name": name, "detail": detail, "ms": round((now - last) * 1000)})
            last = now

        try:
            post_id = post_data.get("id")
            if self.db.request_exists_by_post_id(post_id):
                result["error"] = "This post is already in the system"
                return result

            # Redact first, so a leaked key is never stored or sent to an LLM provider.
            title, title_secrets = redact_secrets(post_data.get("title") or "")
            body, body_secrets = redact_secrets(post_data.get("selftext") or "")
            secrets = list(dict.fromkeys(title_secrets + body_secrets))
            stage("Ingest", f"Redacted {', '.join(secrets)}" if secrets else "No leaked secrets")

            tags = triage(title, body, secret_leaked=bool(secrets))
            stage("Triage", f"{tags.intent}, {tags.urgency} urgency, {tags.sentiment}")

            draft = self.get_rag_tool().draft(title, body)
            retrieval = draft.retrieval
            stage("Retrieve and draft", f"{len(retrieval.chunks)} sources, {retrieval.confidence:.0%} confidence")

            reply = (SECRET_WARNING if secrets else "") + draft.text
            report = analyze_text(reply)
            flags = list(report["flags"])
            flags += [
                {"type": "secret", "severity": "critical", "message": f"{kind} found in the question (redacted)"}
                for kind in secrets
            ]
            stage("Moderate", f"{len(flags)} flag(s)" if flags else "No flags")

            request_id = str(uuid.uuid4())
            citations = [chunk.to_citation() for chunk in retrieval.chunks]
            self.db.add_request(
                {
                    "id": request_id,
                    "subreddit": post_data.get("subreddit") or "unknown",
                    "post_id": post_id,
                    "post_title": title,
                    "post_content": body,
                    "post_author": post_data.get("author") or "unknown",
                    "post_url": post_data.get("url") or "",
                    "status": "pending",
                    "drafted_reply": reply,
                    "moderation_score": report["risk_score"],
                    "moderation_flags": flags,
                    "agent_confidence": retrieval.confidence,
                    "citations": citations,
                    "processing_time": time.perf_counter() - started,
                    "intent": tags.intent,
                    "urgency": tags.urgency,
                    "sentiment": tags.sentiment,
                    "priority": tags.priority,
                    "triage_signals": tags.signals,
                    "draft_source": draft.source,
                    "is_demo": is_demo,
                }
            )
            self.db.log_user_action(
                "draft_generated",
                request_id,
                user_id="agent",
                action_data={
                    "confidence": retrieval.confidence,
                    "draft_source": draft.source,
                    "sources": [chunk.id for chunk in retrieval.chunks],
                    "triage": tags.to_dict(),
                    "flags": flags,
                },
            )
            if retrieval.confidence < LOW_CONFIDENCE:
                self._log_gap(request_id, "low_confidence", title, retrieval.confidence, citations,
                              keywords=retrieval.missing_terms)
            stage("Queue", "Waiting for a maintainer")

            result.update(
                success=True,
                request_id=request_id,
                drafted_reply=reply,
                moderation_flags=flags,
                confidence=retrieval.confidence,
                triage=tags.to_dict(),
                citations=citations,
                draft_source=draft.source,
            )
        except Exception as error:  # noqa: BLE001 - one bad post must not stop ingestion
            logger.exception("Could not process question")
            result["error"] = str(error)
        return result

    def _log_gap(
        self,
        request_id: str,
        reason: str,
        title: str,
        confidence: float,
        citations: List[Dict[str, Any]],
        keywords: Optional[List[str]] = None,
        note: str = "",
    ) -> None:
        closest = f"{citations[0]['file']} \u203a {citations[0]['section']}" if citations else ""
        self.db.log_doc_gap(
            request_id,
            reason,
            title,
            list(dict.fromkeys(keywords or words(title)))[:6],
            confidence,
            closest,
            note,
        )

    # --------------------------------------------------------------- decisions

    def approve_request(self, request_id: str, admin_feedback: str = "", edited_reply: str = "") -> Dict[str, Any]:
        """Approve a pending reply and post it, or simulate posting in dry-run mode.

        The request is marked approved only after posting succeeds. If posting fails it
        goes back to the queue, so a reply is never recorded as sent when it was not.
        """
        result: Dict[str, Any] = {
            "success": False,
            "reddit_posted": False,
            "dry_run": True,
            "edited": False,
            "error": None,
            "reddit_reply_id": None,
        }
        request = self.db.get_request_by_id(request_id)
        if not request:
            result["error"] = "Request not found"
            return result

        drafted = (request["drafted_reply"] or "").strip()
        final = (edited_reply or "").strip() or drafted
        if not final:
            result["error"] = "The reply is empty"
            return result
        leaked = redact_secrets(final)[1]
        if leaked:
            result["error"] = f"The reply contains a {leaked[0]}. Remove it before approving."
            return result
        if not self.db.claim_request(request_id):
            status = (self.db.get_request_by_id(request_id) or request)["status"]
            result["error"] = f"This request is already {status}"
            return result

        dry_run = is_dry_run() or bool(request.get("is_demo"))
        result["dry_run"] = dry_run
        try:
            outcome = self._post(request, final, dry_run)
        except Exception as error:  # noqa: BLE001 - report the failure and keep the reply in the queue
            logger.exception("Posting failed")
            outcome = {"status": "error", "message": str(error)}

        if outcome.get("status") not in {"success", "skipped"}:
            self.db.release_request(request_id)
            message = outcome.get("message") or "Unknown error"
            self.db.log_user_action("post_failed", request_id, action_data={"error": message})
            result["error"] = f"Posting failed, so the reply is still in the queue: {message}"
            return result

        posted = outcome["status"] == "success" and not dry_run
        edited = final != drafted
        self.db.update_request_status(request_id, "approved", final_reply=final, human_feedback=admin_feedback)
        self.db.log_user_action(
            "request_approved",
            request_id,
            action_data={
                "edited": edited,
                "dry_run": dry_run,
                "posted": posted,
                "reply_id": outcome.get("reply_id"),
                "feedback": admin_feedback,
            },
        )
        similarity = SequenceMatcher(None, drafted, final, autojunk=False).ratio() if edited else 1.0
        if similarity < REWRITE_SIMILARITY:
            self._log_decision_gap(request, "edited", admin_feedback)
        result.update(
            success=True,
            reddit_posted=posted,
            edited=edited,
            reddit_reply_id=outcome.get("reply_id"),
            message=outcome.get("message"),
        )
        return result

    def _post(self, request: Dict[str, Any], reply: str, dry_run: bool) -> Dict[str, Any]:
        if dry_run:
            return {
                "status": "success",
                "message": "Simulated: nothing was sent to Reddit",
                "reply_id": f"dry_run_{request['id'][:8]}",
            }
        reddit = self._get_reddit_tool()
        if not reddit:
            return {"status": "error", "message": "Reddit credentials are not configured"}
        if not request.get("post_id"):
            return {"status": "error", "message": "This request has no Reddit post to reply to"}
        return reddit.post_reply(request["post_id"], reply) or {"status": "error", "message": "No response"}

    def reject_request(self, request_id: str, admin_feedback: str = "") -> Dict[str, Any]:
        """Reject a pending reply and record why."""
        request = self.db.get_request_by_id(request_id)
        if not request:
            return {"success": False, "error": "Request not found"}
        if not self.db.claim_request(request_id):
            return {"success": False, "error": f"This request is already {request['status']}"}
        self.db.update_request_status(request_id, "rejected", human_feedback=admin_feedback or "Rejected")
        self.db.log_user_action("request_rejected", request_id, action_data={"feedback": admin_feedback})
        self._log_decision_gap(request, "rejected", admin_feedback)
        return {"success": True, "error": None}

    def _log_decision_gap(self, request: Dict[str, Any], reason: str, note: str) -> None:
        from oss_community_agent.ui.utils.helpers import parse_citations

        self._log_gap(
            request["id"],
            reason,
            request["post_title"] or "",
            request.get("agent_confidence") or 0.0,
            parse_citations(request.get("citations")),
            note=note,
        )

    # ----------------------------------------------------------------- queries

    def get_pending_requests(self) -> List[Dict[str, Any]]:
        """Requests waiting for a person, most pressing first."""
        return self.db.get_pending_requests()

    def get_request_stats(self) -> Dict[str, int]:
        """Request counts by status."""
        return self.db.get_request_stats()


approval_workflow = ApprovalWorkflow()
