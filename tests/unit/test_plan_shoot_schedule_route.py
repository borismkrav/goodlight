"""Checks `PATCH /api/plans/{plan_id}/shoot-schedule` through FastAPI.

A fake plan service stands in for the real one, so the tests run the real route,
the request body validation, and the 404 and 409 mapping with no database. A
wrong rule here would let the Overview tab send half a time window, show the
person a 500 where it needs a reason it can print, or edit a plan the caller does
not own.
"""

from datetime import date, time
from typing import cast
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.person_dependencies import person_id_from_header
from backend.api.plan_dependencies import plan_service_from_app
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.api.plan_router import plans_router
from backend.plan.plan_service import (
    PlanService,
    ReplyRejected,
    ScheduleChangeRejected,
)
from backend.schemas.models import Plan, ShootScheduleChange
from tests.unit.plan_service_fake import OwnedPlanService
from tests.unit.plan_service_support import PLAN_ID, build_stored_plan

PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b1")
PAST_DATE = date(year=2020, month=1, day=1)
ARCHIVED_PLAN_SUBJECT = "archived"


class FakeScheduleEditPlanService(OwnedPlanService):
    """Owns one plan, records edits, and raises the errors the real service raises.

    Attributes:
        edits: The changes `edit_shoot_schedule` received, in order.
    """

    def __init__(self, *, owned_plan_id: UUID) -> None:
        """Remember the owned plan and start with no recorded edits."""
        super().__init__(owned_plan_id=owned_plan_id)
        self.edits: list[ShootScheduleChange] = []

    def edit_shoot_schedule(
        self, *, plan_id: UUID, shoot_schedule_change: ShootScheduleChange
    ) -> Plan:
        """Record the change, or refuse the way `PlanService` does.

        A date in `PAST_DATE` raises `ScheduleChangeRejected`, and the subject
        `ARCHIVED_PLAN_SUBJECT` raises `ReplyRejected`, the two refusals the
        route has to turn into HTTP 409.
        """
        if shoot_schedule_change.shoot_date == PAST_DATE:
            raise ScheduleChangeRejected(
                detail="That date and time are already over, so choose a time that is still ahead."
            )
        if shoot_schedule_change.subject == ARCHIVED_PLAN_SUBJECT:
            raise ReplyRejected(detail="The session is archived.")
        self.edits.append(shoot_schedule_change)
        return build_stored_plan(plan_id=plan_id)


@pytest.fixture(name="fake_plan_service")
def fake_plan_service_fixture() -> FakeScheduleEditPlanService:
    """Return the fake service the client's route calls."""
    return FakeScheduleEditPlanService(owned_plan_id=PLAN_ID)


@pytest.fixture(name="client")
def client_fixture(fake_plan_service: FakeScheduleEditPlanService) -> TestClient:
    """Return a client for an app with only the plan router and the real error handlers."""
    app = FastAPI()
    register_plan_error_handlers(app)
    app.include_router(router=plans_router, prefix="/api")
    app.dependency_overrides[plan_service_from_app] = lambda: cast(
        PlanService, fake_plan_service
    )
    app.dependency_overrides[person_id_from_header] = lambda: PERSON_ID
    return TestClient(app)


def test_a_change_of_date_and_time_reaches_the_service_and_returns_the_plan(
    client: TestClient, fake_plan_service: FakeScheduleEditPlanService
) -> None:
    """The browser's text values become a `ShootScheduleChange`, and the plan comes back."""
    response = client.patch(
        f"/api/plans/{PLAN_ID}/shoot-schedule",
        json={
            "shoot_date": "2026-11-02",
            "window_start_local": "17:30",
            "window_end_local": "19:00",
        },
    )

    assert response.status_code == 200
    assert response.json()["plan_id"] == str(PLAN_ID)
    recorded_change = fake_plan_service.edits[0]
    assert recorded_change.shoot_date == date(year=2026, month=11, day=2)
    assert recorded_change.window_start_local == time(hour=17, minute=30)
    assert recorded_change.window_end_local == time(hour=19)
    assert recorded_change.subject is None


def test_a_subject_alone_is_a_valid_change(
    client: TestClient, fake_plan_service: FakeScheduleEditPlanService
) -> None:
    """The subject pencil sends only the subject, trimmed."""
    response = client.patch(
        f"/api/plans/{PLAN_ID}/shoot-schedule", json={"subject": "  skyline  "}
    )

    assert response.status_code == 200
    assert fake_plan_service.edits[0].subject == "skyline"


@pytest.mark.parametrize(
    "invalid_body",
    [
        {},
        {"window_start_local": "17:30"},
        {"window_end_local": "19:00"},
        {"subject": "   "},
        {"shoot_date": "not-a-date"},
        {"window_start_local": "25:00", "window_end_local": "19:00"},
    ],
)
def test_a_body_that_saves_nothing_or_half_a_window_is_a_422(
    client: TestClient,
    fake_plan_service: FakeScheduleEditPlanService,
    invalid_body: dict[str, str],
) -> None:
    """The service is never called for a body the model rejects."""
    response = client.patch(
        f"/api/plans/{PLAN_ID}/shoot-schedule", json=invalid_body
    )

    assert response.status_code == 422
    assert fake_plan_service.edits == []


def test_a_refused_change_is_a_409_with_the_reason(
    client: TestClient, fake_plan_service: FakeScheduleEditPlanService
) -> None:
    """The Overview tab prints `detail`, so it must carry the service's words."""
    response = client.patch(
        f"/api/plans/{PLAN_ID}/shoot-schedule",
        json={"shoot_date": PAST_DATE.isoformat()},
    )

    assert response.status_code == 409
    assert "already over" in response.json()["detail"]
    assert fake_plan_service.edits == []


def test_an_archived_or_finished_plan_is_a_409(client: TestClient) -> None:
    """`_load_open_plan` raises `ReplyRejected`, which the same handler maps to 409."""
    response = client.patch(
        f"/api/plans/{PLAN_ID}/shoot-schedule", json={"subject": ARCHIVED_PLAN_SUBJECT}
    )

    assert response.status_code == 409


def test_a_plan_of_someone_else_is_a_404(
    client: TestClient, fake_plan_service: FakeScheduleEditPlanService
) -> None:
    """The caller cannot change the schedule of a plan they do not own."""
    response = client.patch(
        f"/api/plans/{uuid4()}/shoot-schedule", json={"subject": "skyline"}
    )

    assert response.status_code == 404
    assert fake_plan_service.edits == []
