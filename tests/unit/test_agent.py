"""Agent entry point."""

from unittest.mock import MagicMock

import pytest

from oss_community_agent.agent import orchestrator


@pytest.fixture
def agent(workflow, monkeypatch):
    monkeypatch.setattr(orchestrator, "approval_workflow", workflow)
    return orchestrator


def _reddit(monkeypatch, posts):
    tool = MagicMock()
    tool.search_questions.return_value = posts
    monkeypatch.setattr(orchestrator, "get_reddit_tool", lambda: tool)
    return tool


POSTS = [
    {"id": "p1", "title": "How do I set up the environment?", "selftext": "", "url": "", "author": "a"},
    {"id": "p2", "title": "Is there a Helm chart?", "selftext": "", "url": "", "author": "b"},
]


def test_run_queues_each_post_and_never_posts(agent, monkeypatch):
    tool = _reddit(monkeypatch, POSTS)
    result = agent.run_oss_agent("setup", "test")
    assert result["status"] == "completed"
    assert len(result["processed_requests"]) == result["pending_approvals"] == 2
    tool.post_reply.assert_not_called()


def test_second_run_skips_posts_already_queued(agent, monkeypatch):
    _reddit(monkeypatch, POSTS)
    agent.run_oss_agent("setup", "test")
    result = agent.run_oss_agent("setup", "test")
    assert result["processed_requests"] == [] and len(result["skipped"]) == 2


def test_submission_id_limits_the_run(agent, monkeypatch):
    _reddit(monkeypatch, POSTS)
    result = agent.run_oss_agent("setup", "test", submission_id="p2")
    assert [r["title"] for r in result["processed_requests"]] == ["Is there a Helm chart?"]


def test_no_results_does_not_invent_a_question(agent, monkeypatch, workflow):
    _reddit(monkeypatch, [])
    assert agent.run_oss_agent("setup", "test")["posts_found"] == 0
    assert workflow.get_pending_requests() == []


def test_missing_credentials_are_reported(agent):
    result = agent.run_oss_agent("setup", "test")
    assert result["status"] == "failed" and "credentials" in result["error"]


def test_demo_queues_every_sample(agent):
    result = agent.run_demo()
    assert result["status"] == "completed" and len(result["queued"]) == len(agent.SAMPLE_QUESTIONS)
