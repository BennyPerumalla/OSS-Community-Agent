# Frequently Asked Questions

## How do I set up the environment?
You need Python 3.11 or newer. We recommend `uv` with a virtual environment:

```bash
uv venv
uv pip install -r requirements.txt
python scripts/run_ui.py
```

No API keys are needed to try the dashboard. Without a `.env` file the agent runs in dry-run mode and quotes the documentation instead of calling an LLM.

## Can I try the agent without Reddit API credentials?
Yes. Open the dashboard and use **Try with Sample Question**. The question goes through the full workflow (retrieval, triage, draft, moderation, approval and audit log) and nothing is posted to Reddit.

## How does the human-in-the-loop approval work?
Every drafted reply waits in the Approval Queue with status `pending`. A maintainer can approve it, edit it before approving, or reject it. The agent never posts a reply that a person has not approved, and `AUTO_APPROVAL` does not bypass this step.

## Why are my Reddit posts not showing up?
Check these in order:

1. `DRY_RUN` must be `false` in `.env`. It defaults to `true`, which simulates posting without sending anything to Reddit.
2. The reply must be approved in the Approval Queue. Pending replies are never posted.
3. `USER_AGENT` should be unique and descriptive, as Reddit's API rules require.
4. The subreddit must be public and must allow bot replies.

Restart the app after changing `.env`.

## What are the Reddit API rate limits?
Reddit limits how many API requests each OAuth client can make per minute. The agent retries with exponential backoff when Reddit reports a rate limit, so a slow reply usually means it is waiting. Tune this with `REDDIT_MAX_RETRIES` and `REDDIT_BASE_SLEEP`.

## I pasted an API key or token in a public post. What should I do?
Revoke or rotate the key immediately with the service that issued it, then edit or delete the post. Deleting the post alone is not enough, because public posts are copied and indexed quickly. Never share `.env` files or keys in an issue, a thread or a screenshot.
