<div align="center">

# OSS Community Agent

**Answers your community's questions from your project's own docs. A maintainer approves every reply.**

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Status: active development](https://img.shields.io/badge/status-active%20development-orange)](CHANGELOG.md)

[Demo](#try-it-in-60-seconds) · [Features](#what-makes-it-different) · [Architecture](#architecture) · [Quick Start](#try-it-in-60-seconds) · [Contributing](#contributing)

</div>

---

## Why This Exists

- **The same questions keep coming back.** Answering them takes time from the people who maintain the project. This agent drafts the answer, and you decide whether it goes out.
- **Chatbots make things up.** A confident wrong answer costs more trust than a slow one. Every draft here shows the documentation it came from, and when the docs don't cover a question, the agent says so.
- **Communities are scattered.** People ask where they already are. This is a layer between those places and your docs, not another platform to move everyone to. It works with Reddit today, and [more are planned](#roadmap-built-with-the-community).

A named maintainer stays responsible for what the project says. Nothing is posted without their approval.

## What Makes It Different

| | |
| --- | --- |
| 📎 **Sources and confidence** | Each draft shows the excerpts it used, with file and line numbers, and a high, medium or low confidence badge. |
| 🚦 **Intent and urgency triage** | Questions are labelled as bug, FAQ, feature request or new contributor. Urgent and frustrated ones move to the top, with the words that triggered it shown. |
| 📚 **Missing Docs Report** | Questions the docs couldn't answer, and drafts you rejected or rewrote, are grouped by topic so you know what to document next. |
| 🔒 **Dry run by default** | Approved replies are simulated until you explicitly set `DRY_RUN=false`. |
| ▶️ **Try with Sample Question** | Runs the full workflow with no API keys and no Reddit account. |

**Open about how it works.** Confidence measures how much of the question the matching docs cover. It is not the probability that an answer is right. Triage uses fixed rules you can read in [`triage.py`](src/oss_community_agent/tools/triage.py). Every draft, edit and decision goes in an audit log.

**Yours to run.** It runs on your machine, and the queue and logs live in a local SQLite file. Use Groq, OpenAI, a local Ollama model or no LLM at all. If you choose a hosted provider, questions and doc excerpts are sent to it, with any API keys and tokens the agent recognises removed first.

## Architecture

```mermaid
flowchart TD
    A[Question in<br/>Reddit or sample] --> B[Remove leaked secrets<br/>and triage]
    B --> C[Search the docs<br/>RAG with ChromaDB]
    C -->|covered| D[Draft a reply<br/>LLM, or quoted docs without one]
    C -->|not covered| E[Say the docs<br/>don't cover it]
    D --> F[Moderation check]
    E --> F
    F --> G{Human approval<br/>queue}
    G -->|approve| H[Post to Reddit<br/>simulated in dry run]
    G -->|reject| I[Not posted]
    G -.->|every decision| J[(Audit log)]
    E -.-> K[(Missing Docs Report)]
    G -.->|rejected or rewritten| K
```

The dashboard is a Streamlit app. The code is in [`src/oss_community_agent/`](src/oss_community_agent): `tools/` holds search, triage, moderation and Reddit, and `ui/` holds the pages, approval workflow and database.

## Try It in 60 Seconds

You need Python 3.11 or newer and [uv](https://docs.astral.sh/uv/). The first install downloads the dependencies, so allow longer on a slow connection.

```bash
git clone https://github.com/BennyPerumalla/OSS-Community-Agent.git
cd OSS-Community-Agent
uv venv
uv pip install -r requirements.txt
uv run --no-project python scripts/run_ui.py
```

<details>
<summary>Using pip instead</summary>

```bash
git clone https://github.com/BennyPerumalla/OSS-Community-Agent.git
cd OSS-Community-Agent
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/run_ui.py
```

</details>

### Run the demo, no API keys

1. Open http://localhost:8501.
2. On the Dashboard, choose a sample and press **Try with Sample Question**.
3. Open the **Approval Queue** to check the sources, then edit, approve or reject the draft.
4. Open **Logs & Analytics** to see the decision recorded.

The samples cover a documented FAQ, an urgent bug report, a question the docs don't answer, a new contributor and a leaked API key. Sample replies are never posted, even with live posting on.

### Use it on your project

Copy the settings template with `cp .env.example .env`. Everything in it is optional and explained there.

1. **Your docs:** put Markdown files in `data/corpus/`, then rebuild the index from Settings → Documentation.
2. **Written replies:** add a Groq or OpenAI key, or point it at Ollama. Without an LLM, drafts quote your docs.
3. **Reddit:** add credentials for a "script" app from [Reddit's app page](https://www.reddit.com/prefs/apps).
4. **Live posting:** set `DRY_RUN=false` when you're ready. Every reply still needs approval.

Git ignores `.env`. Never commit it.

## Roadmap (Built with the Community)

**Works today**

- [x] Reddit scanning, and posting after approval
- [x] Cited drafts with confidence, triage and moderation
- [x] Approval queue, audit log and Missing Docs Report
- [x] Sample-question demo without API keys

**Planned, not built yet**

- [ ] GitHub Issues adapter
- [ ] Discord adapter
- [ ] Discourse, Mastodon and Matrix adapters
- [ ] Learning from maintainers' edits. Edits are recorded today, but they don't change later drafts.

Which of these would help your project most? [Open an issue](https://github.com/BennyPerumalla/OSS-Community-Agent/issues) and tell us. Recent changes are in the [changelog](CHANGELOG.md).

## Contributing

First-time contributors are welcome, and you don't need to know AI to help. Good places to start are clearer docs, a new sample question or a missing triage phrase. If you're unsure, open an issue and ask.

```bash
uv pip install -r requirements.txt -r requirements-dev.txt
uv run --no-project pytest
```

The tests need no credentials. See the [contributing guide](CONTRIBUTING.md) and [code of conduct](CODE_OF_CONDUCT.md).

## Credits

This version builds on the [original OSS Community Agent](https://github.com/BennyPerumalla/OSS-Community-Agent/tree/af0a793), submitted to AgentHack 2025 by:

- **Benny Perumalla** - _Lead Developer_ - [benny01r@gmail.com](mailto:benny01r@gmail.com)
- **Md. Irshad Siddi** - _Backend Developer_ - [mohammadirshadsiddi@gmail.com](mailto:mohammadirshadsiddi@gmail.com)
- **Sukesh Reddy** - _Frontend Developer_ - [lyricsofsongs96@gmail.com](mailto:lyricsofsongs96@gmail.com)
- **Hareeswar Reddy** - _DevOps Engineer_ - [ahreddy05@gmail.com](mailto:ahreddy05@gmail.com)

It stands on [ChromaDB](https://www.trychroma.com), [LangChain](https://www.langchain.com), [Streamlit](https://streamlit.io) and [PRAW](https://praw.readthedocs.io), with [Groq](https://groq.com) as an optional LLM provider. The original version was built on the Portia AI SDK. That SDK is no longer published, so this version runs its own pipeline.

Released under the [MIT License](LICENSE).
