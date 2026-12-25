# Changelog

## 2.0.0 (unreleased)

Changes since [`af0a793`](https://github.com/BennyPerumalla/OSS-Community-Agent/commit/af0a793) (5 December 2026).

### Added

- Sample questions that run the full workflow without credentials
- Source excerpts with line numbers, and a confidence badge, beside each draft
- Intent, urgency and sentiment triage, with a priority-ordered queue
- Missing Docs Report
- Detection and removal of leaked API keys, tokens and passwords
- Audit log page

### Changed

- Documentation search works without any setup, using a small built-in embedding stored in ChromaDB. OpenAI, Ollama and MiniLM embeddings are optional.
- Without an LLM key, or if the LLM call fails, drafts quote the docs instead of failing
- Questions the docs don't cover get a reply that says so, and never reach the LLM
- The dashboard shows only measured numbers. Placeholder metrics, and settings that saved nothing, are gone.
- New interface: one accent colour, no emoji, tables and figures that never cut off, and layouts that also fit a half-width window. The approval queue lists questions beside a single review, with Approve, Edit & Approve and Reject in one bar. Needs Streamlit 1.69 or later.
- The Portia SDK is no longer published, so an in-repo pipeline replaces it

### Fixed

- The app crashed at startup without a Groq key
- `.env`, database and stylesheet paths broke after the move to `src/`
- Replies were marked approved before posting succeeded. A failed post now returns to the queue.
- Approving twice could post twice
- Posted text could lose underscores and other characters
- A scheduler bug saved requests with a misspelt status, which hid them from the queue
