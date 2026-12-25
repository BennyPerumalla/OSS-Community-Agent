#!/usr/bin/env python3
"""Start the dashboard and its background subreddit monitoring.

Monitoring runs inside the dashboard process: choose subreddits in Settings >
Monitoring and add Reddit credentials. This command is kept as an alias of run_ui.py.
"""

from run_ui import main

if __name__ == "__main__":
    raise SystemExit(main())
