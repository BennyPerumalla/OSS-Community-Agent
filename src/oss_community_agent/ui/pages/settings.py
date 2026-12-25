"""Settings: credentials, monitored subreddits, documentation and diagnostics."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import streamlit as st
from dotenv import set_key

from oss_community_agent.config import ENV_FILE, get_secret, is_dry_run, reddit_configured
from oss_community_agent.tools.rag import SUPPORTED_EXTS
from oss_community_agent.ui.components import Column, cell, page_header, section, table, wrapping_columns
from oss_community_agent.ui.utils.agent_integration import agent_integration
from oss_community_agent.ui.utils.approval_workflow import approval_workflow
from oss_community_agent.ui.utils.reddit_auth import test_reddit_auth
from oss_community_agent.ui.utils.scheduler import sync_schedule

LLM_PROVIDERS = ["none", "groq", "openai", "ollama"]
EMBED_PROVIDERS = ["local", "minilm", "openai", "ollama", "none"]


def render_settings_page() -> None:
    """Render the settings page."""
    page_header("Settings")
    credentials, monitoring, documentation, diagnostics = st.tabs(
        ["Credentials", "Monitoring", "Documentation", "Diagnostics"]
    )
    with credentials:
        _render_credentials()
    with monitoring:
        _render_monitoring()
    with documentation:
        _render_documentation()
    with diagnostics:
        _render_diagnostics()


def _option_index(options: list[str], name: str, default: str) -> int:
    value = (os.getenv(name) or default).lower()
    return options.index(value) if value in options else options.index(default)


def _render_credentials() -> None:
    def secret(label: str, name: str) -> str:
        placeholder = "Already set" if get_secret(name) else "Not set"
        return st.text_input(label, type="password", placeholder=placeholder, key=f"cred_{name}")

    with st.form("credentials", border=False):
        st.caption("Saved to .env in the project folder, which Git ignores. Leave a field blank to keep its value.")
        section("Drafting and search")
        left, right = wrapping_columns("llm_fields", 2)
        with left:
            llm = st.selectbox("LLM provider", LLM_PROVIDERS, index=_option_index(LLM_PROVIDERS, "LLM_PROVIDER", "none"))
            groq_key = secret("Groq API key", "GROQ_API_KEY")
        with right:
            embed = st.selectbox(
                "Embedding provider",
                EMBED_PROVIDERS,
                index=_option_index(EMBED_PROVIDERS, "EMBED_PROVIDER", "local"),
                help="'local' needs no key or download. 'minilm' downloads a small model on first use.",
            )
            openai_key = secret("OpenAI API key", "OPENAI_API_KEY")
        section("Reddit", "Only needed to scan subreddits and post.")
        left, right = wrapping_columns("reddit_fields", 2)
        with left:
            client_id = secret("Client ID", "REDDIT_CLIENT_ID")
            username = st.text_input("Username", value=get_secret("REDDIT_USERNAME") or "")
        with right:
            client_secret = secret("Client secret", "REDDIT_CLIENT_SECRET")
            password = secret("Password", "REDDIT_PASSWORD")
        saved = st.form_submit_button("Save", type="primary")

    if saved:
        values = {
            "LLM_PROVIDER": llm,
            "EMBED_PROVIDER": embed,
            "GROQ_API_KEY": groq_key,
            "OPENAI_API_KEY": openai_key,
            "REDDIT_CLIENT_ID": client_id,
            "REDDIT_CLIENT_SECRET": client_secret,
            "REDDIT_USERNAME": username,
            "REDDIT_PASSWORD": password,
        }
        ENV_FILE.touch(exist_ok=True)
        for name, value in values.items():
            if value.strip():
                set_key(str(ENV_FILE), name, value.strip())
        st.success("Saved to .env. Restart the app to use the new values.")

    if reddit_configured() and st.button("Test Reddit connection"):
        names = {"client_id": "CLIENT_ID", "client_secret": "CLIENT_SECRET", "username": "USERNAME", "password": "PASSWORD"}
        details = {field: get_secret(f"REDDIT_{name}") for field, name in names.items()}
        details["user_agent"] = os.getenv("USER_AGENT") or "oss-community-agent/2.0"
        result = test_reddit_auth(details)
        if result["valid"]:
            st.success(f"Connected as u/{result['username']}")
        else:
            st.error(f"Could not connect: {result['errors']}")


def _render_monitoring() -> None:
    db = approval_workflow.db
    settings = db.get_agent_settings()
    st.toggle(
        "Dry run",
        value=is_dry_run(),
        disabled=True,
        help="Set DRY_RUN in .env and restart. It can't be switched off from the browser.",
    )
    st.toggle("Human approval required", value=True, disabled=True, help="Always on. The agent never posts by itself.")

    current = settings.get("monitored_subreddits", [])
    raw = st.text_input(
        "Subreddits to check every 15 minutes",
        value=", ".join(current),
        placeholder="learnpython, django",
        help="New unanswered posts are drafted into the Approval Queue.",
    )
    if st.button("Save monitoring", type="primary"):
        names = [name.strip().removeprefix("r/") for name in raw.split(",") if name.strip()]
        settings["monitored_subreddits"] = names
        db.save_agent_settings(settings)
        if sync_schedule(names):
            st.success(f"Checking {len(names)} subreddit(s) every 15 minutes while the app is running.")
        elif names:
            st.warning("Saved. Checking starts once Reddit credentials are set.")
        else:
            st.success("Saved. Monitoring is off.")


def _render_documentation() -> None:
    rag = approval_workflow.get_rag_tool()
    info = rag.index_info()
    st.markdown(f"**{info['chunks']} chunks** from **{info['files']} files** in `{rag.corpus}`")
    st.caption(f"Search: {info['embeddings']}. Indexed: {info['indexed_at'] or 'not indexed'}.")

    uploads = st.file_uploader(
        "Add documentation", type=[ext.lstrip(".") for ext in SUPPORTED_EXTS], accept_multiple_files=True
    )
    if uploads and st.button(f"Add {len(uploads)} file(s)", type="primary"):
        rag.corpus.mkdir(parents=True, exist_ok=True)
        existing = [u.name for u in uploads if (rag.corpus / Path(u.name).name).exists()]
        if existing:
            st.error(f"Already in the documentation: {', '.join(existing)}. Rename the file and try again.")
        else:
            for upload in uploads:
                (rag.corpus / Path(upload.name).name).write_bytes(upload.getvalue())
            rag.refresh()
            st.success(f"Indexed {rag.index_info()['chunks']} chunks.")
    if st.button("Rebuild index"):
        rag.rebuild()
        st.success(f"Rebuilt: {rag.index_info()['chunks']} chunks.")


def _render_diagnostics() -> None:
    health = agent_integration.get_agent_health()
    with sqlite3.connect(health["database_path"]) as connection:
        integrity = connection.execute("PRAGMA quick_check").fetchone()[0]
    checks = [
        ("Database", f"{integrity}, {health['stats']['total']} questions in {health['database_path']}"),
        ("Documentation index", f"{health['index']['embeddings']}, {health['index']['chunks']} chunks"),
        ("Drafting", health["llm"]),
        ("Reddit credentials", "Set" if health["reddit_configured"] else "Not set"),
        ("Posting", "Dry run" if health["dry_run"] else "Live"),
    ]
    table([Column("Check", "word"), Column("Result")], [(cell(name), cell(value)) for name, value in checks])
