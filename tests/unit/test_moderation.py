"""Secret redaction and risk scoring."""

import pytest

from oss_community_agent.tools.moderation import analyze_text, redact_secrets

# Assembled at runtime so secret scanners don't mistake the fixtures for real keys.
FAKES = {
    "Groq API key": "gsk_" + "a1B2" * 8,
    "OpenAI API key": "sk-proj-" + "a1B2" * 8,
    "Anthropic API key": "sk-ant-" + "a1B2" * 8,
    "GitHub token": "ghp_" + "a1B2" * 9,
    "AWS access key": "AKIA" + "ABCD1234" * 2,
    "URL with password": "postgres://admin:" + "hunter2@db.internal/prod",
}


@pytest.mark.parametrize(("kind", "secret"), FAKES.items())
def test_known_secrets_are_redacted(kind, secret):
    text, found = redact_secrets(f"config: {secret} please help")
    assert found == [kind]
    assert secret not in text and "please help" in text


def test_assigned_credentials_are_redacted():
    text, found = redact_secrets("REDDIT_CLIENT_SECRET=x9f8a7s6d5f4g3h2")
    assert found == ["credential"]
    assert "x9f8a7s6d5f4g3h2" not in text


@pytest.mark.parametrize(
    "text",
    ["Set GROQ_API_KEY=your_api_key_here_123", "GROQ_API_KEY=<paste>", "Use a token: see the docs", "", None],
)
def test_documentation_is_not_mistaken_for_secrets(text):
    assert redact_secrets(text) == (text or "", [])


def test_risk_scores():
    assert analyze_text("Run uv venv and you are set.")["risk_score"] == 0.0
    leaked = analyze_text(FAKES["Groq API key"])
    assert leaked["is_flagged"] and leaked["risk_score"] == 1.0


def test_keywords_match_whole_words_only():
    assert not analyze_text("This hackathon project exploits nothing")["is_flagged"]
    assert analyze_text("Just run rm -rf / to fix it")["is_flagged"]
