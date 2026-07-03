.PHONY: run test test-m1 test-m2 test-m3 test-m4 test-m5 test-cov \
        lint typecheck db-up db-down migrate migration install

# ---------------------------------------------------------------------------
# Server
# ---------------------------------------------------------------------------

run:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# ---------------------------------------------------------------------------
# Testing
# ---------------------------------------------------------------------------

test:
	pytest tests/

test-m1:
	pytest tests/ingestion/ -v

test-m2:
	pytest tests/guardrail/ -v

test-m3:
	pytest tests/retrieval/ -v

test-m4:
	pytest tests/llm/ -v

test-m5:
	pytest tests/session/ -v

test-integration:
	pytest tests/integration/ -v

test-cov:
	pytest tests/ --cov=app --cov-report=term-missing

# ---------------------------------------------------------------------------
# Code quality
# ---------------------------------------------------------------------------

lint:
	ruff check app/ tests/
	ruff format app/ tests/

typecheck:
	mypy app/

# Run both
check: lint typecheck

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

db-up:
	docker compose up -d postgres

db-down:
	docker compose down

migrate:
	alembic upgrade head

# Usage: make migration m="add document_chunks table"
migration:
	alembic revision --autogenerate -m "$(m)"

# ---------------------------------------------------------------------------
# Installation
# ---------------------------------------------------------------------------

install:
	uv pip install -e ".[all,dev]"

install-module:
	@echo "Usage: make install-module m=ingestion"
	uv pip install -e ".[$(m),dev]"
