"""Decisions, untrusted text and theming in the real Streamlit app."""

import re
import tomllib

import pytest
from streamlit.testing.v1 import AppTest

from oss_community_agent.config import PROJECT_ROOT
from oss_community_agent.ui import styles
from oss_community_agent.ui.utils.approval_workflow import approval_workflow
from oss_community_agent.ui.utils.database import DatabaseManager
from oss_community_agent.ui.utils.helpers import escape_markdown

HOSTILE = "First line\n\n![x](https://evil.invalid/p.png)\n\n<img src=x onerror=alert(1)> **bold**"
EMOJI = re.compile("[\u2600-\u27bf\u2b00-\u2bff\ufe0f\U0001f000-\U0001faff]")


@pytest.fixture
def db(tmp_path, rag, monkeypatch):
    """Give the app an empty database of its own."""
    database = DatabaseManager(str(tmp_path / "ui.db"))
    monkeypatch.setattr(approval_workflow, "db", database)
    monkeypatch.setattr(approval_workflow, "_rag_tool", rag)
    return database


def _ask(post_id, title, body=""):
    post = {"id": post_id, "title": title, "selftext": body, "subreddit": "opensource", "author": "someone"}
    result = approval_workflow.process_reddit_query(post)
    assert result["success"]
    return result["request_id"]


def _open(page="approval"):
    app = AppTest.from_file(str(PROJECT_ROOT / "src/oss_community_agent/ui/app.py"), default_timeout=60)
    app.session_state["current_page"] = page
    app.run()
    assert not app.exception
    return app


def _html(app):
    return "\n".join(element.proto.body for element in app.get("html"))


def test_edit_and_approve_stores_the_edited_reply(db):
    request_id = _ask("a1", "How do I set up the environment?")
    app = _open()
    app.text_area(key=f"reply_{request_id}").set_value("My own answer")
    app.button(key=f"edit_approve_{request_id}").click().run()
    assert not app.exception
    stored = db.get_request_by_id(request_id)
    assert (stored["status"], stored["final_reply"]) == ("approved", "My own answer")
    assert any("Your edit was saved" in message.value for message in app.success)


def test_edit_and_approve_without_an_edit_decides_nothing(db):
    request_id = _ask("a1", "How do I set up the environment?")
    app = _open()
    app.button(key=f"edit_approve_{request_id}").click().run()
    assert "hasn&#x27;t changed" in _html(app)
    assert db.get_request_by_id(request_id)["status"] == "pending"


def test_reject_stores_the_reason_and_shows_the_empty_queue(db):
    request_id = _ask("a1", "How do I set up the environment?")
    app = _open()
    app.text_input(key=f"reason_{request_id}").set_value("Outdated")
    app.button(key=f"reject_{request_id}").click().run()
    stored = db.get_request_by_id(request_id)
    assert (stored["status"], stored["human_feedback"]) == ("rejected", "Outdated")
    assert "Nothing to review" in _html(app)


def test_unfinished_edits_survive_switching_questions(db):
    ids = [_ask("a1", "How do I set up the environment?"), _ask("a2", "What does DRY_RUN do?")]
    app = _open()
    first = app.radio(key="queue_selection").value
    other = next(request_id for request_id in ids if request_id != first)
    app.text_area(key=f"reply_{first}").set_value("Half finished").run()
    app.radio(key="queue_selection").set_value(other).run()
    assert app.text_area[0].key == f"reply_{other}"
    app.radio(key="queue_selection").set_value(first).run()
    assert app.text_area(key=f"reply_{first}").value == "Half finished"


def test_next_question_is_selected_after_a_decision(db):
    ids = [_ask(f"a{n}", title) for n, title in enumerate(["What does DRY_RUN do?", "Where is the database?", "Help"])]
    app = _open()
    first = app.radio(key="queue_selection").value
    app.button(key=f"approve_{first}").click().run()
    assert not app.exception
    assert app.radio(key="queue_selection").value in set(ids) - {first}


def test_live_posting_is_announced(db, monkeypatch):
    request_id = _ask("a1", "How do I set up the environment?")
    monkeypatch.setenv("DRY_RUN", "false")
    app = _open()
    assert "Live posting is on" in _html(app)
    assert "nothing is posted" not in _html(app)
    assert app.button(key=f"approve_{request_id}").label == "Approve & Post"


def test_question_text_is_never_interpreted(db):
    hostile = _ask("a1", "![a](https://evil.invalid/a.png) **urgent**", HOSTILE)
    _ask("a2", "What does DRY_RUN do?")
    app = _open()
    app.radio(key="queue_selection").set_value(hostile).run()
    assert "&lt;img src=x" in _html(app)
    for page in ("approval", "dashboard", "logs", "monitor"):
        app.button(key=f"nav_{page}").click().run()
        assert not app.exception
        assert "<img" not in _html(app)
        assert not any("![x](" in markdown.value for markdown in app.markdown)


def test_escape_markdown_breaks_links():
    escaped = escape_markdown("https://a.b www.c.d me@e.f *b*")
    assert "\\*b\\*" in escaped
    unescaped = escaped.replace("\\", "")
    assert not re.search(r"https?://|www\.|\w@\w", unescaped)


@pytest.mark.parametrize("page", ["dashboard", "approval", "logs", "monitor", "settings"])
def test_no_emoji_in_labels(db, page):
    _ask("a1", "How do I set up the environment?")
    app = _open(page)
    labels = [button.label for button in app.button] + [h.value for h in [*app.title, *app.header, *app.subheader]]
    labels += [tab.label for tab in app.tabs] + [expander.label for expander in app.expander]
    assert not [text for text in [*labels, _html(app)] if EMOJI.search(text)]


def test_theme_file_matches_the_tokens():
    config = tomllib.loads((PROJECT_ROOT / ".streamlit/config.toml").read_text(encoding="utf-8"))
    theme = config["theme"]
    expected = {
        "primaryColor": styles.ACCENT,
        "linkColor": styles.ACCENT,
        "backgroundColor": styles.CANVAS,
        "secondaryBackgroundColor": styles.SURFACE,
        "textColor": styles.TEXT,
        "borderColor": styles.BORDER,
    }
    for name, tone in (("green", "good"), ("orange", "warn"), ("red", "bad")):
        expected[f"{name}TextColor"], expected[f"{name}BackgroundColor"] = styles.TONES[tone]
    assert {key: theme[key] for key in expected} == expected
    assert theme["sidebar"]["backgroundColor"] == styles.SIDEBAR
