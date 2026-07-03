from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class TutorAgentError(Exception):
    """Base exception for all tutor agent errors."""


class DocumentNotFoundError(TutorAgentError):
    """Raised when a document ID does not exist."""


class SessionNotFoundError(TutorAgentError):
    """Raised when a session ID does not exist."""


class ModuleAccessDeniedError(TutorAgentError):
    """Raised when an employee tries to access an unassigned module."""


class IngestionError(TutorAgentError):
    """Raised when document ingestion fails."""


class LLMError(TutorAgentError):
    """Raised when the LLM provider returns an error."""


class GuardrailBlockedError(TutorAgentError):
    """Raised when a query is blocked by the scope guardrail."""


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers on the FastAPI app."""

    @app.exception_handler(DocumentNotFoundError)
    async def document_not_found_handler(
        request: Request, exc: DocumentNotFoundError
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(SessionNotFoundError)
    async def session_not_found_handler(
        request: Request, exc: SessionNotFoundError
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(ModuleAccessDeniedError)
    async def module_access_denied_handler(
        request: Request, exc: ModuleAccessDeniedError
    ) -> JSONResponse:
        return JSONResponse(status_code=403, content={"detail": str(exc)})

    @app.exception_handler(LLMError)
    async def llm_error_handler(
        request: Request, exc: LLMError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=502,
            content={"detail": "LLM provider error. Please try again."},
        )
