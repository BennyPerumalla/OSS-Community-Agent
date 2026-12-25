"""Small text helpers shared by retrieval, triage and reporting."""

from __future__ import annotations

import re

STOPWORDS = frozenset(
    """a about after again all already also am an and another any anybody anyone are as asap at be
    because been before being both but by can cannot cant could did didnt do does doesnt doing dont
    down each else even ever every for from further get gets getting give go goes going gone good got
    guys had has have having he hello help hey hi him his how however i if im in into is isnt it its
    ive just keep know like ll lot make makes many may maybe me might more most much must my need
    needs new no not now of off ok on once one only onto or other our out over own people please pls
    possible really re right same say see seem seems she should so some someone something still such
    sure take thank thanks than that the their them then there these they thing things this those
    through to too tried try trying two under until up upon us use used using ve very want wants was
    way we well were what when where whether which while who why will wish with without wont would
    yes yet you your question questions anything everything nothing currently instead start started
    urgent urgently asap immediately blocked blocking blocker deadline launch frustrating frustrated
    ridiculous annoying fix fixed fixing broken problem problems issue issues work works working worked
    hours days weeks ago today whats thats switch best way great nice love awesome""".split()
)

_TOKEN = re.compile(r"[a-z0-9]+")


def stem(token: str) -> str:
    """Very light suffix stripping, enough to match install/installs/installing."""
    if len(token) > 5 and token.endswith("ies"):
        return token[:-3] + "y"
    for suffix in ("ation", "ing", "ed", "es", "s"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 4 and not token.endswith("ss"):
            token = token[: -len(suffix)]
            break
    return token[:-1] if len(token) > 4 and token.endswith("e") else token


def words(text: str) -> list[str]:
    """Meaningful lower-case words in order, before stemming."""
    cleaned = re.sub(r"https?://\S+", " ", (text or "").lower()).replace("\u2019", "'")
    cleaned = re.sub(r"'(?:d|s|m|re|ve|ll)\b", "", cleaned).replace("'", "")
    return [w for w in _TOKEN.findall(cleaned) if w not in STOPWORDS and len(w) > 1]


def terms(text: str) -> list[str]:
    """Stemmed meaningful terms, in order and with duplicates."""
    return [stem(w) for w in words(text)]
