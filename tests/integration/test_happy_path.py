"""
End-to-end integration tests.

Requires a running Postgres instance with pgvector.
Run with: make test-integration
"""
import pytest


class TestHappyPath:
    def test_upload_document_then_ask_question(self) -> None:
        # Steps:
        # 1. POST /tutor/documents with sample PDF bytes
        # 2. Poll /tutor/documents/{id}/status until ready
        # 3. POST /tutor/sessions
        # 4. POST /tutor/sessions/{id}/messages with relevant question
        # 5. Assert response is grounded (grounded=True, sources not empty)
        pytest.skip("Not yet implemented")

    def test_out_of_scope_query_returns_redirect(self) -> None:
        pytest.skip("Not yet implemented")

    def test_feedback_is_recorded(self) -> None:
        pytest.skip("Not yet implemented")
