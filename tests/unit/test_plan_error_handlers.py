"""Checks that the plan routes turn service errors into 404 and 409 responses.

The services raise plain exceptions and know nothing about HTTP. The handlers
registered by `register_plan_error_handlers` do that translation, so a route
does not need its own try/except.
"""

from typing import cast
from uuid import UUID

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.agent.agent_service import SessionNotFound
from backend.api.person_dependencies import person_id_from_header
from backend.api.plan_dependencies import plan_service_from_app
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.api.plan_router import plans_router
from backend.plan.plan_location_service import (
    LocationOptionNotFound,
    LocationOptionRejected,
)
from backend.plan.plan_service import PlanNotFound, PlanService, ReplyRejected
from tests.unit.plan_service_support import SESSION_ID, PERSON_ID, PLAN_ID

SESSION_URL = f"/api/plans/{PLAN_ID}/sessions/{SESSION_ID}"


class RaisingPlanService:
    """Stand-in for `PlanService` whose every method raises the given error."""

    def __init__(self, *, error: Exception) -> None:
        """Keep the error to raise."""
        self._error = error

    def assert_plan_owned_by(self, *, plan_id: UUID, person_id: UUID) -> None:
        """Accept every plan so the route under test is the one that raises."""

    def assert_session_in_plan(self, *, plan_id: UUID, session_id: UUID) -> None:
        """Accept every session so the route under test is the one that raises."""

    def get_plan(self, *, plan_id: UUID) -> None:
        """Raise the error."""
        raise self._error

    def approve_location_option(
        self, *, plan_id: UUID, session_id: UUID, location_option_id: str
    ) -> None:
        """Raise the error."""
        raise self._error


def _client_for(*, error: Exception) -> TestClient:
    """Build an app with the plan router and handlers over a raising service."""
    app = FastAPI()
    register_plan_error_handlers(app)
    app.include_router(router=plans_router, prefix="/api")

    def raising_service() -> PlanService:
        return cast(PlanService, RaisingPlanService(error=error))

    app.dependency_overrides[plan_service_from_app] = raising_service
    app.dependency_overrides[person_id_from_header] = lambda: PERSON_ID
    return TestClient(app)


def test_missing_plan_is_a_404() -> None:
    """`PlanNotFound` becomes a 404 with a fixed message."""
    response = _client_for(error=PlanNotFound()).get(f"/api/plans/{PLAN_ID}")

    assert response.status_code == 404
    assert response.json() == {"detail": "plan not found"}


def test_missing_location_option_is_a_404() -> None:
    """`LocationOptionNotFound` becomes a 404 that names the card."""
    response = _client_for(error=LocationOptionNotFound()).post(
        f"{SESSION_URL}/location-options/card-1/approve"
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "location option not found"}


def test_rejected_reply_is_a_409_with_the_reason() -> None:
    """`ReplyRejected` becomes a 409 that carries the service's reason."""
    response = _client_for(error=ReplyRejected(detail="plan is archived")).post(
        f"{SESSION_URL}/location-options/card-1/approve"
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "plan is archived"}


def test_rejected_location_option_is_a_409_with_the_reason() -> None:
    """`LocationOptionRejected` becomes a 409 that carries the service's reason."""
    response = _client_for(error=LocationOptionRejected(detail="not ready")).post(
        f"{SESSION_URL}/location-options/card-1/approve"
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "not ready"}


def test_plan_owned_by_someone_else_is_a_404() -> None:
    """A plan the caller does not own is reported as missing, not forbidden."""
    app = FastAPI()
    register_plan_error_handlers(app)
    app.include_router(router=plans_router, prefix="/api")

    class OtherPersonsPlanService:
        """Stand-in whose ownership check always fails."""

        def assert_plan_owned_by(self, *, plan_id: UUID, person_id: UUID) -> None:
            """Raise as if the plan belonged to another person."""
            raise PlanNotFound

    app.dependency_overrides[plan_service_from_app] = lambda: cast(
        PlanService, OtherPersonsPlanService()
    )
    app.dependency_overrides[person_id_from_header] = lambda: PERSON_ID

    response = TestClient(app).get(f"/api/plans/{PLAN_ID}")

    assert response.status_code == 404
    assert response.json() == {"detail": "plan not found"}


def test_session_of_another_plan_is_a_404() -> None:
    """A session id that does not belong to the plan in the URL is reported as missing."""
    app = FastAPI()
    register_plan_error_handlers(app)
    app.include_router(router=plans_router, prefix="/api")

    class ForeignSessionPlanService:
        """Stand-in that owns the plan but not the session."""

        def assert_plan_owned_by(self, *, plan_id: UUID, person_id: UUID) -> None:
            """Accept the plan."""

        def assert_session_in_plan(self, *, plan_id: UUID, session_id: UUID) -> None:
            """Raise as if the session belonged to another plan."""
            raise SessionNotFound

    app.dependency_overrides[plan_service_from_app] = lambda: cast(
        PlanService, ForeignSessionPlanService()
    )
    app.dependency_overrides[person_id_from_header] = lambda: PERSON_ID

    response = TestClient(app).post(f"{SESSION_URL}/confirm-shoot-schedule")

    assert response.status_code == 404
    assert response.json() == {"detail": "session not found"}
