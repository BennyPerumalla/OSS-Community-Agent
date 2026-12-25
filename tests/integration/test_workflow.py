"""The whole path from question to audit log."""

import json
import sqlite3
from unittest.mock import MagicMock

import pytest

from oss_community_agent.demo import SAMPLES_BY_KEY
from oss_community_agent.doc_gaps import build_report, to_markdown
from oss_community_agent.ui.utils.database import DatabaseManager

POST = {"id": "abc", "title": "How do I set up the environment?", "selftext": "", "subreddit": "x", "author": "me"}


def _actions(workflow, request_id):
    return [action["action_type"] for action in reversed(workflow.db.get_user_actions(request_id))]


def _go_live(workflow, monkeypatch, outcome):
    monkeypatch.setenv("DRY_RUN", "false")
    reddit = MagicMock()
    reddit.post_reply.side_effect = outcome if isinstance(outcome, Exception) else None
    reddit.post_reply.return_value = outcome
    workflow._reddit_tool = reddit
    return reddit


def test_sample_question_goes_from_draft_to_audit_log(workflow):
    result = workflow.process_sample_question("faq")
    assert result["success"], result["error"]
    request = workflow.db.get_request_by_id(result["request_id"])
    citation = json.loads(request["citations"])[0]
    assert {"file", "section", "content", "start_line", "end_line", "score"} <= citation.keys()
    assert request["status"] == "pending" and request["is_demo"] == 1

    approved = workflow.approve_request(result["request_id"])
    assert approved["success"] and approved["dry_run"] and not approved["reddit_posted"]
    assert _actions(workflow, result["request_id"]) == ["draft_generated", "request_approved"]


def test_pressing_questions_float_to_the_top(workflow):
    for key in ("faq", "urgent_bug", "doc_gap", "secret_leak"):
        workflow.process_sample_question(key)
    titles = [request["post_title"] for request in workflow.get_pending_requests()]
    assert titles[:2] == [SAMPLES_BY_KEY["secret_leak"].title, SAMPLES_BY_KEY["urgent_bug"].title]


def test_leaked_secret_is_never_stored(workflow):
    result = workflow.process_sample_question("secret_leak")
    with sqlite3.connect(workflow.db.db_path) as connection:
        dump = "\n".join(connection.iterdump())
    assert "gsk_" not in dump and "REDACTED Groq API key" in dump
    assert result["triage"]["urgency"] == "critical"
    assert "revoke or rotate" in result["drafted_reply"]


def test_sample_questions_are_never_posted_even_when_live(workflow, monkeypatch):
    reddit = _go_live(workflow, monkeypatch, {"status": "success", "reply_id": "r1"})
    result = workflow.approve_request(workflow.process_sample_question("faq")["request_id"])
    assert result["success"] and result["dry_run"]
    reddit.post_reply.assert_not_called()


def test_live_approval_posts_exactly_what_was_approved_once(workflow, monkeypatch):
    reddit = _go_live(workflow, monkeypatch, {"status": "success", "reply_id": "r1"})
    request_id = workflow.process_reddit_query(POST)["request_id"]
    text = 'Set `REDDIT_CLIENT_ID` in **.env**, then run "uv venv" & restart.'
    assert workflow.approve_request(request_id, edited_reply=text)["reddit_posted"]
    assert not workflow.approve_request(request_id)["success"]
    reddit.post_reply.assert_called_once_with("abc", text)


@pytest.mark.parametrize("outcome", [{"status": "error", "message": "boom"}, RuntimeError("boom")])
def test_failed_posting_keeps_the_reply_in_the_queue(workflow, monkeypatch, outcome):
    _go_live(workflow, monkeypatch, outcome)
    request_id = workflow.process_reddit_query(POST)["request_id"]
    result = workflow.approve_request(request_id)
    assert not result["success"] and "boom" in result["error"]
    assert workflow.db.get_request_by_id(request_id)["status"] == "pending"
    assert _actions(workflow, request_id)[-1] == "post_failed"


@pytest.mark.parametrize("value", ["true", "", "TRUE", "yes", "typo"])
def test_anything_but_an_explicit_false_is_a_dry_run(workflow, monkeypatch, value):
    reddit = _go_live(workflow, monkeypatch, {"status": "success"})
    monkeypatch.setenv("DRY_RUN", value)
    workflow.approve_request(workflow.process_reddit_query(POST)["request_id"])
    reddit.post_reply.assert_not_called()


def test_replies_containing_secrets_cannot_be_approved(workflow):
    request_id = workflow.process_reddit_query(POST)["request_id"]
    result = workflow.approve_request(request_id, edited_reply="Use gsk_" + "a1B2" * 8)
    assert not result["success"]
    assert workflow.db.get_request_by_id(request_id)["status"] == "pending"


def test_the_same_post_is_only_queued_once(workflow):
    assert workflow.process_reddit_query(POST)["success"]
    assert not workflow.process_reddit_query(POST)["success"]
    assert len(workflow.get_pending_requests()) == 1


def test_documentation_gaps_are_recorded(workflow):
    first = workflow.process_sample_question("doc_gap")["request_id"]
    second = workflow.process_reddit_query({**POST, "title": "Any Kubernetes Helm chart available?"})["request_id"]
    workflow.reject_request(first, "Needs a deployment guide")
    topics = build_report(workflow.db.get_doc_gaps())
    assert len(topics) == 1
    assert set(topics[0].questions) == {first, second}
    assert topics[0].reasons == {"low_confidence", "rejected"}
    assert "Helm chart" in to_markdown(topics)


def test_only_substantial_edits_count_as_gaps(workflow):
    small = workflow.process_reddit_query(POST)
    workflow.approve_request(small["request_id"], edited_reply=small["drafted_reply"] + "\n\nThanks!")
    assert workflow.db.get_doc_gaps() == []
    large = workflow.process_reddit_query({**POST, "id": "def"})
    workflow.approve_request(large["request_id"], edited_reply="Please see the wiki.")
    assert [gap["reason"] for gap in workflow.db.get_doc_gaps()] == ["edited"]


def test_existing_databases_are_upgraded_in_place(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as connection:
        connection.execute(
            "CREATE TABLE requests (id TEXT PRIMARY KEY, timestamp DATETIME, subreddit TEXT NOT NULL, post_id TEXT, "
            "post_title TEXT, status TEXT, agent_confidence REAL, created_at DATETIME)"
        )
        connection.execute("INSERT INTO requests (id, subreddit, status) VALUES ('old', 'python', 'pending')")
    connection.close()
    for _ in range(2):  # upgrading twice must be harmless
        database = DatabaseManager(str(path))
    assert database.get_pending_requests()[0]["id"] == "old"
