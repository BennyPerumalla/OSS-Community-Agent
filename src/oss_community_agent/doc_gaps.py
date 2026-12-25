"""Turn individual documentation gaps into a ranked "Missing Docs" report."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from oss_community_agent.tools.text import stem

REASONS = {
    "low_confidence": "Docs didn't cover it",
    "rejected": "Maintainer rejected the draft",
    "edited": "Maintainer rewrote the draft",
}


@dataclass
class GapTopic:
    """Questions that point at the same missing documentation."""

    keywords: list[str]
    questions: dict[str, str] = field(default_factory=dict)
    reasons: set[str] = field(default_factory=set)
    confidences: list[float] = field(default_factory=list)
    closest_doc: str = ""
    last_seen: str = ""
    stems: set[str] = field(default_factory=set)

    @property
    def label(self) -> str:
        """Readable topic name."""
        return ", ".join(self.keywords[:4]) or "General"

    @property
    def count(self) -> int:
        """Number of distinct questions."""
        return len(self.questions)

    @property
    def average_confidence(self) -> float:
        """Mean retrieval confidence across the questions."""
        return sum(self.confidences) / len(self.confidences) if self.confidences else 0.0


def build_report(gaps: list[dict[str, Any]]) -> list[GapTopic]:
    """Group gaps that share at least half of their keywords, most-asked topics first."""
    topics: list[GapTopic] = []
    for gap in gaps:
        keywords = gap.get("keywords") or []
        stems = {stem(word) for word in keywords}
        topic = next(
            (
                t
                for t in topics
                if gap["request_id"] in t.questions
                or (stems and len(stems & t.stems) / min(len(stems), len(t.stems) or 1) >= 0.5)
            ),
            None,
        )
        if topic is None:
            topic = GapTopic(keywords=list(keywords), closest_doc=gap.get("closest_doc") or "")
            topic.stems = set(stems)
            topics.append(topic)
        if gap["request_id"] not in topic.questions:
            topic.questions[gap["request_id"]] = gap["question"]
            topic.confidences.append(gap.get("confidence") or 0.0)
        topic.reasons.add(gap["reason"])
        topic.last_seen = max(topic.last_seen, str(gap.get("created_at") or ""))
    return sorted(topics, key=lambda t: (-t.count, t.average_confidence))


def to_markdown(topics: list[GapTopic]) -> str:
    """Render the report as Markdown, ready to paste into a docs issue."""
    lines = ["# Missing Docs Report", ""]
    for topic in topics:
        lines += [
            f"## {topic.label}",
            "",
            f"- Questions: {topic.count}",
            f"- Average confidence: {topic.average_confidence:.0%}",
            f"- Why: {'; '.join(REASONS.get(r, r) for r in sorted(topic.reasons))}",
        ]
        if topic.closest_doc:
            lines.append(f"- Closest existing doc: {topic.closest_doc}")
        lines += ["", "Asked as:", "", *(f"- {question}" for question in topic.questions.values()), ""]
    return "\n".join(lines)
