"""Checks that an exception leaving a route becomes a JSON error response.

These tests use a small FastAPI app that registers
`unexpected_exception_handler`. They do not start the real app, because
that app's lifespan opens Postgres.
"""

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel

from backend.api.unexpected_exception_handler import (
    UNEXPECTED_ERROR_DETAIL,
    unexpected_exception_handler,
)
from backend.main import app as application


class RequiredName(BaseModel):
    """A body with one required field, used to trigger a 422."""

    name: str


def build_app_with_handler() -> FastAPI:
    """Build an app whose only extra behavior is the shared exception handler.

    The real app's lifespan connects to Postgres. This app exists so the
    tests can raise on purpose and read the HTTP response.
    """
    app = FastAPI()
    app.add_exception_handler(
        exc_class_or_status_code=Exception,
        handler=unexpected_exception_handler,
    )

    @app.get(path="/boom")
    def raise_runtime_error() -> None:
        raise RuntimeError("boom")

    @app.get(path="/empty")
    def raise_empty_runtime_error() -> None:
        raise RuntimeError()

    @app.get(path="/missing")
    def raise_not_found() -> None:
        raise HTTPException(status_code=404, detail="plan not found")

    @app.post(path="/needs-body")
    def require_name(*, body: RequiredName) -> RequiredName:
        return body

    return app


def test_real_app_registers_the_handler() -> None:
    """The process app uses this handler, so a route cannot raise past it."""
    assert application.exception_handlers[Exception] is unexpected_exception_handler


def test_runtime_error_returns_a_fixed_message() -> None:
    """A raised RuntimeError becomes status 500 and a sentence that hides the error text."""
    client = TestClient(app=build_app_with_handler(), raise_server_exceptions=False)

    response = client.get(url="/boom")

    assert response.status_code == 500
    assert response.json() == {"detail": UNEXPECTED_ERROR_DETAIL}
    assert "boom" not in response.text


def test_empty_exception_message_uses_the_same_fixed_message() -> None:
    """An exception with no message still puts the same non-empty detail on the response."""
    client = TestClient(app=build_app_with_handler(), raise_server_exceptions=False)

    response = client.get(url="/empty")

    assert response.status_code == 500
    assert response.json() == {"detail": UNEXPECTED_ERROR_DETAIL}


def test_http_exception_keeps_its_status_and_detail() -> None:
    """A known HTTP error stays on FastAPI's own handler, so a 404 is not a 500."""
    client = TestClient(app=build_app_with_handler(), raise_server_exceptions=False)

    response = client.get(url="/missing")

    assert response.status_code == 404
    assert response.json() == {"detail": "plan not found"}


def test_missing_json_body_stays_a_validation_error() -> None:
    """A missing request body stays status 422, which the catch-all must not replace."""
    client = TestClient(app=build_app_with_handler(), raise_server_exceptions=False)

    response = client.post(url="/needs-body")

    assert response.status_code == 422
