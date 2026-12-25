"""Sample community questions for trying the workflow without Reddit credentials."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SampleQuestion:
    """A realistic question that exercises one path through the workflow."""

    key: str
    label: str
    title: str
    body: str
    author: str


SAMPLE_QUESTIONS: tuple[SampleQuestion, ...] = (
    SampleQuestion(
        "faq",
        "\U0001f4d6 Documented FAQ",
        "How do I set up the environment?",
        "I'm on a fresh laptop and want to run the dashboard. What do I need to install?",
        "curious_dev",
    ),
    SampleQuestion(
        "urgent_bug",
        "\U0001f6a8 Urgent, frustrated bug report",
        "My Reddit posts are still not showing up!!!",
        "This is really frustrating. I approved several replies hours ago and none of my posts are showing up "
        "on the subreddit. We're blocked on this for our launch, please help ASAP.",
        "stressed_maintainer",
    ),
    SampleQuestion(
        "doc_gap",
        "\U0001f573\ufe0f Question the docs don't answer",
        "Is there a Helm chart for deploying to Kubernetes?",
        "We run everything on Kubernetes and would like to autoscale the agent.",
        "platform_engineer",
    ),
    SampleQuestion(
        "contributor",
        "\U0001f331 New contributor",
        "I'd like to make my first contribution, where do I start?",
        "I'm new to open source. Is there a good first issue I could pick up?",
        "first_timer",
    ),
    SampleQuestion(
        "secret_leak",
        "\U0001f511 Accidentally leaked API key",
        "Groq API key not working, drafts just quote the docs",
        # Made-up value in the shape of a real key, so the redaction step has something to catch.
        "My .env has GROQ_API_KEY=" + "gsk_" + "Demo0Fake1Key2Not3Real4Value5Sample6 and LLM_PROVIDER=groq. What's wrong?",
        "oops_user",
    ),
)

SAMPLES_BY_KEY = {sample.key: sample for sample in SAMPLE_QUESTIONS}
