"""Drive the real Streamlit app through the demo."""

import pytest
from streamlit.testing.v1 import AppTest

from oss_community_agent.config import PROJECT_ROOT


@pytest.fixture(scope="module")
def app():
    return AppTest.from_file(str(PROJECT_ROOT / "src/oss_community_agent/ui/app.py"), default_timeout=60).run()


def _button(app, label):
    return next(button for button in app.button if button.label.startswith(label))


def test_demo_loop(app):
    _button(app, "Try with Sample Question").click().run()
    assert not app.exception
    _button(app, "Review in Approval Queue").click().run()
    assert not app.exception
    assert any("data/corpus/faq.md, lines" in expander.label for expander in app.expander)
    assert any("confidence" in markdown.value for markdown in app.markdown)
    _button(app, "Approve").click().run()
    assert not app.exception
    assert any("Nothing was sent" in s.value or "nothing was sent" in s.value for s in app.success)


@pytest.mark.parametrize("page", ["dashboard", "approval", "logs", "monitor", "settings"])
def test_every_page_renders(app, page):
    app.button(key=f"nav_{page}").click().run()
    assert not app.exception
    assert not app.error
