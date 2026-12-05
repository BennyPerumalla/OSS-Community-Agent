.PHONY: install test lint format run-ui run-full
install:
	pip install -r requirements.txt
install-dev:
	pip install -r requirements.txt -r requirements-dev.txt
	pre-commit install
test:
	pytest
lint:
	ruff check src tests scripts
	ruff format --check src tests scripts
format:
	ruff format src tests scripts
	black src tests scripts
run-ui:
	python scripts/run_ui.py
run-full:
	python scripts/run_full_system.py