"""Intent, urgency and sentiment triage."""

import pytest

from oss_community_agent.tools.triage import BUG, CONTRIBUTOR, FAQ, FEATURE, triage


@pytest.mark.parametrize(
    ("title", "body", "intent"),
    [
        ("How do I set up the environment?", "", FAQ),
        ("What are the rate limits?", "", FAQ),
        ("ImportError when starting the app", "Traceback (most recent call last): ...", BUG),
        ("Posts are not showing up", "", BUG),
        ("Please add support for Mastodon", "", FEATURE),
        ("Feature request: dark mode", "", FEATURE),
        ("I'd like to contribute, where do I start?", "Is there a good first issue?", CONTRIBUTOR),
        ("I\u2019d like to contribute", "", CONTRIBUTOR),
        ("", "", FAQ),
    ],
)
def test_intent(title, body, intent):
    assert triage(title, body).intent == intent


def test_production_outage_is_critical():
    assert triage("Production is down after upgrading").urgency == "critical"


def test_frustrated_bug_is_high_urgency_and_outranks_a_calm_one():
    angry = triage("Replies still not working!!!", "This is ridiculous, please fix ASAP")
    calm = triage("Replies are not working", "Not a rush")
    assert (angry.urgency, angry.sentiment) == ("high", "frustrated")
    assert angry.priority > calm.priority > triage("How do I install it?").priority


def test_feature_requests_sink_and_leaked_secrets_rise():
    assert triage("Feature request: themes").urgency == "low"
    assert triage("How do I install it?", secret_leaked=True).urgency == "critical"


def test_shouting_counts_as_frustration_but_acronyms_do_not():
    assert triage("WHY IS NOTHING WORKING ON MY MACHINE").sentiment == "frustrated"
    assert triage("Does the API use JSON or XML?").sentiment == "neutral"
