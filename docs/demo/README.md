# Demo script

No API keys are needed, and nothing is posted.

1. **Set up.** Install as described in the [README](../../README.md). For an empty queue, set `DATABASE_PATH=data/demo.db` in `.env`.
2. **Start.** Run `python scripts/run_ui.py` and open http://localhost:8501.
3. **Documented FAQ.** On the Dashboard, press **Try with Sample Question**. Point out the stages, the source lines and the confidence badge.
4. **Question the docs don't answer.** The agent declines to guess, and the topic appears in the Missing Docs Report.
5. **Urgent bug report.** Open the Approval Queue, where it sits above the others. Edit the reply and approve it.
6. **Leaked API key.** The key is already removed from the stored question.
7. **Audit log.** Open Logs & Analytics to show every draft, edit and decision.
