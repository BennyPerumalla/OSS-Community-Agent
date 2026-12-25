# Getting Started with Our Project

Welcome! This guide takes you from a fresh clone to a running dashboard.

## Requirements
- Python 3.11+
- `uv` (recommended) or `pip`
- Optional: Reddit API credentials, only for monitoring and posting to Reddit
- Optional: a Groq or OpenAI API key, or a local Ollama server, for LLM-written drafts

## Installation
1. Clone the repo: `git clone https://github.com/BennyPerumalla/oss-community-agent.git`
2. Go to the directory: `cd oss-community-agent`
3. Create a virtual environment: `uv venv`
4. Install dependencies: `uv pip install -r requirements.txt`
5. Start the dashboard: `python scripts/run_ui.py`, then open `http://localhost:8501`
