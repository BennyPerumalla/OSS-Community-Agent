"""Central configuration: project paths, environment loading and safety switches.

Everything that needs a path or an environment variable should go through this
module so the CLI, the Streamlit UI and the tests agree on where things live.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"

# Confidence bands shared by the pipeline, the approval queue and the reports.
HIGH_CONFIDENCE = 0.75
LOW_CONFIDENCE = 0.50


def load_env() -> None:
    """Load the project's .env file. Real environment variables take precedence."""
    load_dotenv(ENV_FILE)


def resolve_path(value: str | Path) -> Path:
    """Resolve a configured path, treating relative paths as project-relative."""
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path


def get_secret(name: str) -> str | None:
    """Return a credential, treating blank and template placeholder values as unset."""
    value = (os.getenv(name) or "").strip()
    if not value or value.lower().startswith("your_"):
        return None
    return value


def is_dry_run() -> bool:
    """Live posting needs an explicit DRY_RUN=false; anything else stays safe."""
    return os.getenv("DRY_RUN", "true").strip().lower() not in {"false", "0", "no", "off"}


def reddit_configured() -> bool:
    """True when every credential needed to use the Reddit API is present."""
    names = ("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "REDDIT_USERNAME", "REDDIT_PASSWORD")
    return all(get_secret(name) for name in names)


def confidence_band(score: float | None) -> str:
    """Map a confidence score to 'high', 'medium' or 'low'."""
    score = score or 0.0
    if score >= HIGH_CONFIDENCE:
        return "high"
    return "medium" if score >= LOW_CONFIDENCE else "low"
