"""Checks the Kit tab's routes through FastAPI: the list, adding an item, and changing an item's status.

A fake `PlanGearService` stands in for the real one and a fake plan service
approves the plan, so the tests run the real routes, request validation, and
error mapping with no database. A wrong rule here would show another person's
kit, accept a price with no currency, or answer 500 where the screen needs a
404 or a 409 it can show.
"""

from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.person_dependencies import person_id_from_header
from backend.api.plan_dependencies import plan_service_from_app
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.api.plan_gear_router import plan_gear_router, plan_gear_service_from_app
from backend.plan.plan_gear_service import (
    PlanGearNotFound,
    PlanGearRejected,
    PlanGearService,
)
from backend.plan.plan_service import PlanService
from backend.schemas.plan_gear_models import (
    NewPlanGear,
    OwnedGearChoice,
    PlanGear,
    PlanGearStatus,
    PlanGearUsage,
)
from tests.unit.plan_service_fake import OwnedPlanService

PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b1")
PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a1")
LENS_ITEM_ID = UUID("00000000-0000-0000-0000-0000000000e2")
NOW = datetime(year=2026, month=10, day=19, tzinfo=UTC)


def _plan_gear(*, status: PlanGearStatus = "accepted") -> PlanGear:
    """Return one stored tripod row."""
    return PlanGear(
        plan_gear_id=uuid4(),
        plan_id=PLAN_ID,
        item_id=None,
        gear_type="other",
        display_name="Carbon tripod",
        gear_source="borrowed",
        rental_cost=None,
        rental_currency=None,
        plan_gear_status=status,
        created_at=NOW,
    )


class FakePlanGearRouteService:
    """Returns one row and raises the errors the real service raises."""

    def __init__(self) -> None:
        """Start with no recorded calls."""
        self.added_items: list[NewPlanGear] = []

    def list_plan_gear(self, *, plan_id: UUID) -> list[PlanGear]:
        """Return one row."""
        return [_plan_gear()]

    def list_owned_gear_choices(
        self, *, plan_id: UUID, person_id: UUID
    ) -> list[OwnedGearChoice]:
        """Return one owned lens."""
        return [
            OwnedGearChoice(
                item_id=LENS_ITEM_ID, gear_type="lens", display_name="Sony FE 24-70mm"
            )
        ]

    def add_plan_gear(
        self, *, plan_id: UUID, person_id: UUID, new_plan_gear: NewPlanGear
    ) -> PlanGear:
        """Record the item, or refuse an item named `Duplicate`."""
        if new_plan_gear.display_name == "Duplicate":
            raise PlanGearRejected(detail="That item is already on this plan.")
        self.added_items.append(new_plan_gear)
        return _plan_gear()

    def count_plan_gear_usage(self, *, plan_id: UUID, plan_gear_id: UUID) -> PlanGearUsage:
        """Return that two shots plan the item."""
        return PlanGearUsage(shot_count=2)

    def set_plan_gear_status(
        self, *, plan_id: UUID, plan_gear_id: UUID, plan_gear_status: PlanGearStatus
    ) -> PlanGear:
        """Return the row with the status, or raise for the id of a missing row."""
        if plan_gear_id == UUID(int=0):
            raise PlanGearNotFound
        return _plan_gear(status=plan_gear_status)


@pytest.fixture(name="fake_plan_gear_service")
def fake_plan_gear_service_fixture() -> FakePlanGearRouteService:
    """Return the fake service the client's routes call."""
    return FakePlanGearRouteService()


@pytest.fixture(name="client")
def client_fixture(fake_plan_gear_service: FakePlanGearRouteService) -> TestClient:
    """Return a client for an app with only the plan gear router and the real error handlers."""
    app = FastAPI()
    register_plan_error_handlers(app)
    app.include_router(router=plan_gear_router, prefix="/api")
    app.dependency_overrides[plan_gear_service_from_app] = lambda: cast(
        PlanGearService, fake_plan_gear_service
    )
    app.dependency_overrides[plan_service_from_app] = lambda: cast(
        PlanService, OwnedPlanService(owned_plan_id=PLAN_ID)
    )
    app.dependency_overrides[person_id_from_header] = lambda: PERSON_ID
    return TestClient(app)


def test_the_usage_route_returns_the_number_of_shots_that_plan_the_item(
    client: TestClient,
) -> None:
    """The tab reads this before a removal to warn the person."""
    response = client.get(f"/api/plans/{PLAN_ID}/gear/{UUID(int=5)}/usage")

    assert response.status_code == 200
    assert response.json() == {"shot_count": 2}


def test_the_kit_list_is_returned(client: TestClient) -> None:
    """The tab reads the plan's rows from one GET."""
    response = client.get(f"/api/plans/{PLAN_ID}/gear")

    assert response.status_code == 200
    assert [row["display_name"] for row in response.json()] == ["Carbon tripod"]


def test_the_owned_choices_are_returned_before_the_item_id_route_can_capture_them(
    client: TestClient,
) -> None:
    """`/owned-choices` is its own route, so the form can read the owned items."""
    response = client.get(f"/api/plans/{PLAN_ID}/gear/owned-choices")

    assert response.status_code == 200
    assert response.json() == [
        {
            "item_id": str(LENS_ITEM_ID),
            "gear_type": "lens",
            "display_name": "Sony FE 24-70mm",
        }
    ]


def test_a_plan_of_someone_else_is_a_404(client: TestClient) -> None:
    """The kit of a plan the caller does not own is reported as missing."""
    response = client.get(f"/api/plans/{uuid4()}/gear")

    assert response.status_code == 404


def test_adding_an_owned_item_sends_the_catalog_id_to_the_service(
    client: TestClient, fake_plan_gear_service: FakePlanGearRouteService
) -> None:
    """The body's `item_id` is what the service matches against the inventory."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/gear",
        json={
            "item_id": str(LENS_ITEM_ID),
            "display_name": "Sony FE 24-70mm f/2.8 GM",
            "gear_type": "lens",
            "gear_source": "owned",
        },
    )

    assert response.status_code == 200
    assert fake_plan_gear_service.added_items[0].item_id == LENS_ITEM_ID


def test_an_owned_item_without_a_catalog_id_is_a_422(client: TestClient) -> None:
    """The model rejects it before the service runs."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/gear",
        json={"display_name": "Mystery lens", "gear_type": "lens", "gear_source": "owned"},
    )

    assert response.status_code == 422


def test_a_price_without_a_currency_is_a_422(client: TestClient) -> None:
    """The screen gets a validation error it can show beside the price field."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/gear",
        json={
            "display_name": "Carbon tripod",
            "gear_type": "other",
            "gear_source": "rented",
            "rental_cost": 12.5,
        },
    )

    assert response.status_code == 422


def test_an_item_already_on_the_plan_is_a_409_with_the_reason(client: TestClient) -> None:
    """The screen shows the service's sentence."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/gear",
        json={"display_name": "Duplicate", "gear_type": "other", "gear_source": "borrowed"},
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "That item is already on this plan."}


def test_a_status_change_returns_the_row(client: TestClient) -> None:
    """Accept and Remove both post a status and get the changed row back."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/gear/{uuid4()}/status",
        json={"plan_gear_status": "removed"},
    )

    assert response.status_code == 200
    assert response.json()["plan_gear_status"] == "removed"


def test_a_status_change_of_a_missing_row_is_a_404(client: TestClient) -> None:
    """`PlanGearNotFound` becomes a 404 with a fixed message."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/gear/{UUID(int=0)}/status",
        json={"plan_gear_status": "accepted"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "plan gear not found"}
