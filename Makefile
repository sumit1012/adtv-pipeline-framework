.PHONY: install dev-install test test-fast lint format run demo clean help sample-outputs

# Default target
help:
	@echo "ADTV Pipeline - Available commands:"
	@echo ""
	@echo "  Setup:"
	@echo "    make install      Install production dependencies"
	@echo "    make dev-install  Install with dev dependencies"
	@echo ""
	@echo "  Development:"
	@echo "    make test         Run all tests"
	@echo "    make test-fast    Run tests (skip slow integration tests)"
	@echo "    make lint         Run linter (ruff)"
	@echo "    make format       Format code (ruff)"
	@echo ""
	@echo "  Run:"
	@echo "    make run          Run pipeline with default config (10 tickers)"
	@echo "    make demo         Run minimal demo (3 tickers, fast)"
	@echo ""
	@echo "  Maintenance:"
	@echo "    make clean        Remove outputs and cache files"
	@echo "    make sample-outputs  Generate sample outputs for examples/"

# Setup
install:
	pip install -e .

dev-install:
	pip install -e ".[dev]"

# Development
test:
	pytest tests/ -v

test-fast:
	pytest tests/ -v -m "not slow"

test-cov:
	pytest tests/ --cov=adtv_pipeline --cov-report=term-missing --cov-report=html

lint:
	ruff check src/ tests/

format:
	ruff format src/ tests/
	ruff check --fix src/ tests/

# Run pipeline
run:
	adtv run examples/configs/default_config.yaml

demo:
	adtv run examples/configs/minimal_config.yaml

# Query shortcuts
query-latest:
	@LATEST=$$(ls -td outputs/run_* 2>/dev/null | head -1); \
	if [ -n "$$LATEST" ]; then \
		adtv query "$$LATEST" --latest; \
	else \
		echo "No runs found. Run 'make demo' first."; \
	fi

query-qc:
	@LATEST=$$(ls -td outputs/run_* 2>/dev/null | head -1); \
	if [ -n "$$LATEST" ]; then \
		adtv query "$$LATEST" --qc-summary; \
	else \
		echo "No runs found. Run 'make demo' first."; \
	fi

# Maintenance
clean:
	rm -rf outputs/run_*
	rm -rf .pytest_cache
	rm -rf .ruff_cache
	rm -rf src/*.egg-info
	rm -rf htmlcov
	rm -rf .coverage
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true

# Generate sample outputs for examples/
sample-outputs: demo
	@LATEST=$$(ls -td outputs/run_* | head -1); \
	if [ -n "$$LATEST" ]; then \
		echo "Copying outputs from $$LATEST to examples/outputs/"; \
		cp "$$LATEST"/*.parquet examples/outputs/ 2>/dev/null || true; \
		cp "$$LATEST"/run_manifest.json examples/outputs/sample_run_manifest.json 2>/dev/null || true; \
		echo "Sample outputs created in examples/outputs/"; \
	fi
