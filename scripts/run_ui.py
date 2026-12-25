#!/usr/bin/env python3
"""Start the dashboard: python scripts/run_ui.py [--port 8501]"""

from __future__ import annotations

import argparse
import importlib.util
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
APP = PROJECT_ROOT / "src" / "oss_community_agent" / "ui" / "app.py"


def main() -> int:
    """Launch Streamlit from the project root so its config and .env are found."""
    parser = argparse.ArgumentParser(description="Start the OSS Community Agent dashboard")
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument("--address", default="localhost")
    parser.add_argument("--headless", action="store_true", help="Don't open a browser")
    args = parser.parse_args()

    if importlib.util.find_spec("streamlit") is None:
        print("Streamlit is not installed. Run: uv pip install -r requirements.txt")
        return 1
    if not (PROJECT_ROOT / ".env").exists():
        print("No .env file, so running in dry-run demo mode. Copy .env.example to .env to add credentials.")

    command = [
        sys.executable, "-m", "streamlit", "run", str(APP),
        "--server.port", str(args.port),
        "--server.address", args.address,
        "--server.headless", str(args.headless).lower(),
    ]  # fmt: skip
    try:
        return subprocess.call(command, cwd=PROJECT_ROOT)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
