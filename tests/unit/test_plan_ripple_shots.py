"""Checks the per-plan Ripple shots setting: the default, the service, and `PUT /api/plans/{plan_id}/ripple-shots`.

Ripple shots decides whether moving a scheduled shot also shifts the later shots
in its row (the same location). It is stored on the plan so one plan's choice never changes
another's. A wrong rule here would turn Ripple on for new plans, apply one
switch to every plan, or answer 500 where the screen needs a 404.
"""

from typing import cast
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.person_dependencies import person_id_from_header
from backend.api.plan_dependencies import plan_service_from_app
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.api.plan_router import plans_router
from backend.plan.plan_service import PlanNotFound, PlanService
from backend.schemas.models import Plan
from tests.unit.plan_service_fake import OwnedPlanService
from tests.unit.plan_service_support import (
    MISSING_PLAN_ID,
    PLAN_ID,
    RecordingClaude,
    RecordingDb,
    RecordingPlanLocation,
    RecordingShootSchedule,
    build_plan_service,
    build_stored_plan,
    plan_at_schedule_collected,
)

PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b1")


class FakeRippleShotsPlanService(OwnedPlanService):
    """Owns one plan, records the switch, and raises `PlanNotFound` for an unknown plan.

    Attributes:
        ripple_shots_values: The values `set_plan_ripple_shots` received, in order.
    """

    def __init__(self, *, owned_plan_id: UUID) -> None:
        """Remember the owned plan and start with no recorded values."""
        super().__init__(owned_plan_id=owned_plan_id)
        self.ripple_shots_values: list[bool] = []

    def set_plan_ripple_shots(self, *, plan_id: UUID, ripple_shots: bool) -> Plan:
        """Record the value and return the plan with it."""
        self.ripple_shots_values.append(ripple_shots)
        return build_stored_plan(plan_id=plan_id, ripple_shots=ripple_shots)


@pytest.fixture(name="fake_plan_service")
def fake_plan_service_fixture() -> FakeRippleShotsPlanService:
    """Return the fake service the client's route calls."""
    return FakeRippleShotsPlanService(owned_plan_id=PLAN_ID)


@pytest.fixture(name="client")
def client_fixture(fake_plan_service: FakeRippleShotsPlanService) -> TestClient:
    """Return a client for an app with only the plan router and the real error handlers."""
    app = FastAPI()
    register_plan_error_handlers(app)
    app.include_router(router=plans_router, prefix="/api")
    app.dependency_overrides[plan_service_from_app] = lambda: cast(
        PlanService, fake_plan_service
    )
    app.dependency_overrides[person_id_from_header] = lambda: PERSON_ID
    return TestClient(app)


def _service_with_collected_plan() -> tuple[PlanService, RecordingDb, Plan]:
    """Build a plan service over one plan and return it with its recording database."""
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    collected_plan = plan_at_schedule_collected()
    recording_db.inserted_plans.append(collected_plan)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
        recording_plan_location=RecordingPlanLocation(call_order=call_order),
    )
    return plan_service, recording_db, collected_plan


def test_a_freshly_built_plan_has_ripple_shots_off() -> None:
    """A new plan asks before shifting later shots, until the person turns the switch on."""
    assert build_stored_plan().ripple_shots is False


def test_turning_ripple_shots_off_returns_the_plan_with_the_switch_off(
    client: TestClient,
) -> None:
    """The Shoot Day tab reads the switch from the plan the route returns."""
    response = client.put(f"/api/plans/{PLAN_ID}/ripple-shots", json={"ripple_shots": False})

    assert response.json()["ripple_shots"] is False


def test_turning_ripple_shots_on_reaches_the_service_and_returns_the_plan(
    client: TestClient, fake_plan_service: FakeRippleShotsPlanService
) -> None:
    """The browser's boolean becomes the service argument, and the plan with the new value comes back."""
    response = client.put(f"/api/plans/{PLAN_ID}/ripple-shots", json={"ripple_shots": True})

    assert response.status_code == 200
    assert response.json()["ripple_shots"] is True
    assert fake_plan_service.ripple_shots_values == [True]


@pytest.mark.parametrize("bad_body", [{}, {"ripple_shots": None}, {"ripple_shots": "maybe"}])
def test_a_body_without_a_boolean_is_a_422(
    client: TestClient, bad_body: dict[str, object]
) -> None:
    """The model rejects it before the service runs."""
    response = client.put(f"/api/plans/{PLAN_ID}/ripple-shots", json=bad_body)

    assert response.status_code == 422


def test_the_switch_of_a_plan_of_someone_else_is_a_404(
    client: TestClient, fake_plan_service: FakeRippleShotsPlanService
) -> None:
    """The setting of a plan the caller does not own is reported as missing and nothing is saved."""
    response = client.put(
        f"/api/plans/{MISSING_PLAN_ID}/ripple-shots", json={"ripple_shots": True}
    )

    assert response.status_code == 404
    assert fake_plan_service.ripple_shots_values == []


def test_set_plan_ripple_shots_saves_the_value_on_that_plan_only() -> None:
    """The service writes the column through `planner.set_plan_ripple_shots` and returns the stored plan."""
    plan_service, recording_db, collected_plan = _service_with_collected_plan()

    stored_plan = plan_service.set_plan_ripple_shots(
        plan_id=collected_plan.plan_id, ripple_shots=True
    )

    assert recording_db.ripple_shot_plans[-1].ripple_shots is True
    assert stored_plan.ripple_shots is True
    assert stored_plan.plan_id == collected_plan.plan_id


def test_set_plan_ripple_shots_on_a_missing_plan_raises() -> None:
    """An unknown plan id is `PlanNotFound`, which the route answers with 404."""
    plan_service, _, _ = _service_with_collected_plan()

    with pytest.raises(PlanNotFound):
        plan_service.set_plan_ripple_shots(plan_id=MISSING_PLAN_ID, ripple_shots=True)
