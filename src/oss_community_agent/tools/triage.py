"""Deterministic intent, urgency and sentiment triage for incoming questions.

Rules are used instead of an LLM call so triage is instant, free, explainable to
the maintainer, and still works when no model is configured.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

BUG = "Bug Report"
FAQ = "FAQ"
FEATURE = "Feature Request"
CONTRIBUTOR = "New Contributor"
INTENTS = (BUG, FAQ, FEATURE, CONTRIBUTOR)

URGENCIES = ("critical", "high", "normal", "low")
_URGENCY_POINTS = {"critical": 100, "high": 60, "normal": 20, "low": 10}

_INTENT_RULES: dict[str, list[tuple[str, int]]] = {
    CONTRIBUTOR: [
        (r"\bgood first issues?\b", 4),
        (r"\bfirst[- ]time contributor\b", 4),
        (r"\b(?:want|like|love|how (?:do|can) i|how to|start(?:ed)?|keen) (?:to )?contribut\w*", 4),
        (r"\bcontribut(?:e|ing) to\b", 2),
        (r"\b(?:open|submit|send|make) (?:a |my )?(?:first )?(?:pr|pull request)\b", 2),
        (r"\bnew to open[- ]source\b", 3),
    ],
    FEATURE: [
        (r"\bfeature request\b", 5),
        (r"\b(?:please|could you|can you|would you) (?:please )?(?:add|support|implement)\b", 3),
        (r"\b(?:would be (?:nice|great|cool)|it'd be (?:nice|great))\b", 3),
        (r"\b(?:any )?plans? (?:to|for)\b", 2),
        (r"\bis there (?:a way|support)\b", 1),
        (r"\b(?:do|does|will) (?:you|it|this|the (?:agent|project)) support\b", 2),
    ],
    BUG: [
        (r"\btraceback\b|\bstack ?trace\b|\bsegfault\b", 4),
        (r"\b\w+(?:Error|Exception)\b", 3),
        (r"\b(?:crash\w*|broken|broke|regression)\b", 3),
        (r"\b(?:doesn'?t|does not|isn'?t|not|stopped|never) (?:work\w*|show\w*|load\w*|start\w*|respond\w*)\b", 3),
        (r"\bbug\b", 3),
        (r"\b(?:error|fails?|failing|failed|exception)\b", 2),
    ],
}

_CRITICAL = [
    r"\bproduction (?:is |went )?(?:down|broken|outage)\b",
    r"\b(?:data loss|lost (?:all )?(?:my |our )?data|security (?:hole|issue|vulnerability)|outage)\b",
    r"\b(?:prod|site|everything) is down\b",
]
_URGENT = [
    r"\burgent(?:ly)?\b",
    r"\basap\b",
    r"\bemergency\b",
    r"\bin production\b",
    r"\bblock(?:ed|ing|er)\b",
    r"\bdeadline\b",
    r"\bimmediately\b",
]
_FRUSTRATED = [
    r"\bfrustrat\w+\b",
    r"\b(?:ridiculous|unacceptable|terrible|awful|useless|garbage|fed up|sick of|waste of time)\b",
    r"\b(?:for (?:hours|days|weeks)|third time|still (?:broken|not working)|no one (?:answers|responds))\b",
    r"\b(?:wtf|ffs)\b",
    r"[!?]{3,}",
]
_POSITIVE = [r"\b(?:love|awesome|amazing|great (?:project|work|tool|library)|thank you)\b"]


@dataclass(frozen=True)
class Triage:
    """Result of classifying one question."""

    intent: str
    urgency: str
    sentiment: str
    priority: int
    signals: list[str]

    def to_dict(self) -> dict[str, Any]:
        """Plain-dict form for JSON storage."""
        return asdict(self)


def _hits(patterns: list[str], text: str) -> list[str]:
    return [m.group(0).strip() for p in patterns if (m := re.search(p, text, re.IGNORECASE))]


def _is_shouting(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return len(letters) >= 15 and sum(c.isupper() for c in letters) / len(letters) > 0.6


def triage(title: str, body: str = "", *, secret_leaked: bool = False) -> Triage:
    """Classify a question and give it a sortable priority (higher is more pressing)."""
    text = f"{title}\n{body}".replace("\u2019", "'")

    scores = {
        intent: sum(weight for pattern, weight in rules if re.search(pattern, text, re.IGNORECASE))
        for intent, rules in _INTENT_RULES.items()
    }
    best = max(scores, key=lambda intent: scores[intent])
    intent = best if scores[best] >= 2 else FAQ

    critical, urgent, frustrated = _hits(_CRITICAL, text), _hits(_URGENT, text), _hits(_FRUSTRATED, text)
    if _is_shouting(title):
        frustrated.append("ALL-CAPS title")

    if frustrated:
        sentiment = "frustrated"
    else:
        sentiment = "positive" if _hits(_POSITIVE, text) else "neutral"

    if secret_leaked or critical:
        urgency = "critical"
    elif urgent or (frustrated and intent == BUG):
        urgency = "high"
    elif intent == FEATURE:
        urgency = "low"
    else:
        urgency = "normal"

    priority = _URGENCY_POINTS[urgency]
    priority += 25 if sentiment == "frustrated" else 0
    priority += 10 if intent == BUG else 0

    signals = (["secret leaked"] if secret_leaked else []) + critical + urgent + frustrated
    return Triage(intent, urgency, sentiment, priority, signals)
