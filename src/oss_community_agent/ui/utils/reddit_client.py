"""Read-only Reddit helpers, created on first use so the UI starts without credentials."""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any, Dict, List

import praw

from oss_community_agent.config import get_secret


@lru_cache(maxsize=1)
def _client() -> "praw.Reddit":
    client_id, client_secret = get_secret("REDDIT_CLIENT_ID"), get_secret("REDDIT_CLIENT_SECRET")
    if not (client_id and client_secret):
        raise RuntimeError("Reddit credentials are not configured")
    return praw.Reddit(
        client_id=client_id,
        client_secret=client_secret,
        user_agent=os.getenv("USER_AGENT") or "oss-community-agent/2.0",
    )


def get_unanswered_posts(subreddit_name: str, keywords: str = "", limit: int = 10) -> List[Dict[str, Any]]:
    """Fetch recent posts that have no comments yet, optionally matching keywords."""
    subreddit = _client().subreddit(subreddit_name)
    source = (
        subreddit.search(keywords, sort="new", limit=limit * 3) if keywords else subreddit.new(limit=limit * 3)
    )
    posts: List[Dict[str, Any]] = []
    for post in source:
        if post.num_comments == 0 and not post.stickied:
            posts.append(
                {
                    "id": post.id,
                    "title": post.title,
                    "selftext": post.selftext,
                    "url": f"https://reddit.com{post.permalink}",
                    "author": str(post.author or "unknown"),
                    "subreddit": subreddit_name,
                }
            )
        if len(posts) >= limit:
            break
    return posts
