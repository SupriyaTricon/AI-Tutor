"""
Shared test fixtures for all modules.

Each module's test folder can also define its own conftest.py
for module-specific fixtures.
"""
import asyncio
from typing import Generator

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def event_loop():  # type: ignore[no-untyped-def]
    """Create a single event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """FastAPI test client — does not start the server."""
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# Module-specific fixture hints — implement in each module's conftest.py
# ---------------------------------------------------------------------------
# tests/ingestion/conftest.py  → sample PDF bytes, sample DOCX bytes
# tests/guardrail/conftest.py  → mock allowed_topics, mock embed results
# tests/retrieval/conftest.py  → seeded document_chunks rows
# tests/llm/conftest.py        → mock LLMAdapter returning fixed responses
# tests/session/conftest.py    → seeded sessions and messages
