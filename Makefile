.PHONY: install install-dev test lint format run-ui run-full demo
install:
	pip install -r requirements.txt
install-dev:
	pip install -r requirements.txt -r requirements-dev.txt
test:
	pytest
lint:
	ruff check --select E9,F src/oss_community_agent tests scripts/run_ui.py
format:
	ruff format src/oss_community_agent tests
run-ui:
	python scripts/run_ui.py
run-full:
	python scripts/run_full_system.py
demo:
	PYTHONPATH=src python -m oss_community_agent.agent.orchestrator --mode demo
