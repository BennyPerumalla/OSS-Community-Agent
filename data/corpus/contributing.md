# Contributing

## How to make your first contribution
New contributors are welcome, and you don't need to be an expert.

1. Look for issues labelled `good first issue` on GitHub and comment on the one you'd like to take.
2. Fork the repository and create a branch for your change.
3. Install the development tools: `uv pip install -r requirements.txt -r requirements-dev.txt`
4. Make the change and add a test for it.
5. Run `pytest` and `ruff check --select E9,F src/oss_community_agent tests scripts/run_ui.py`, then open a pull request that explains what changed and why.

Read `CONTRIBUTING.md` in the repository for the full guidelines and `CODE_OF_CONDUCT.md` for how we treat each other.
