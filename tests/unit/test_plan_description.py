"""Checks a plan's optional description: the default, the service, and `PUT /api/plans/{plan_id}/description`.

The description is the text the person writes under the hero photo. A wrong
rule here would store a blank description that the screen and the PDF then
draw as an empty block, accept an editor state the editor cannot open, or
answer 500 where the screen needs a 404.
"""

from typing import Any, cast
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.person_dependencies import person_id_from_header
from backend.api.plan_dependencies import plan_service_from_app
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.api.plan_router import plans_router
from backend.plan.plan_service import (
    PlanDescriptionChangedElsewhere,
    PlanNotFound,
    PlanService,
)
from backend.schemas.models import Plan
from backend.schemas.plan_description_models import PlanDescriptionUpdate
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

EDITOR_STATE: dict[str, Any] = {
    "root": {"type": "root", "children": [], "direction": None, "format": "", "indent": 0, "version": 1}
}


class FakeDescriptionPlanService(OwnedPlanService):
    """Owns one plan, records the saved descriptions, and returns the plan with each.

    Attributes:
        saved_descriptions: The updates `set_plan_description` received, in order.
        listed_plans: The plans `list_plans` returns.
    """

    def __init__(self, *, owned_plan_id: UUID) -> None:
        """Remember the owned plan and start with no recorded updates."""
        super().__init__(owned_plan_id=owned_plan_id)
        self.saved_descriptions: list[PlanDescriptionUpdate] = []
        self.listed_plans: list[Plan] = []

    def list_plans(self, *, person_id: UUID) -> list[Plan]:
        """Return the plans the test put on `listed_plans`."""
        del person_id
        return self.listed_plans

    def set_plan_description(
        self, *, plan_id: UUID, plan_description_update: PlanDescriptionUpdate
    ) -> Plan:
        """Record the update and return the plan with its description."""
        self.saved_descriptions.append(plan_description_update)
        return build_stored_plan(
            plan_id=plan_id,
            description_json=plan_description_update.description_json,
            description_text=plan_description_update.description_text,
        )


@pytest.fixture(name="fake_plan_service")
def fake_plan_service_fixture() -> FakeDescriptionPlanService:
    """Return the fake service the client's route calls."""
    return FakeDescriptionPlanService(owned_plan_id=PLAN_ID)


@pytest.fixture(name="client")
def client_fixture(fake_plan_service: FakeDescriptionPlanService) -> TestClient:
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


def test_a_freshly_built_plan_has_no_description() -> None:
    """The screen and the PDF show a description only after the person wrote one."""
    plan = build_stored_plan()

    assert plan.description_json is None
    assert plan.description_text == ""


def test_saving_a_description_reaches_the_service_and_returns_the_plan_with_it(
    client: TestClient, fake_plan_service: FakeDescriptionPlanService
) -> None:
    """The Overview tab shows the description from the plan the route returns."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/description",
        json={
            "base_description_revision": 1,
            "description_json": EDITOR_STATE,
            "description_text": "Golden hour portraits",
        },
    )

    assert response.status_code == 200
    assert response.json()["description_json"] == EDITOR_STATE
    assert response.json()["description_text"] == "Golden hour portraits"
    assert [update.description_text for update in fake_plan_service.saved_descriptions] == [
        "Golden hour portraits"
    ]


@pytest.mark.parametrize(
    "bad_body",
    [
        {},
        {"description_json": {"children": []}, "description_text": "no root"},
        {"description_json": EDITOR_STATE, "description_text": "x" * 10001},
        {"description_json": {"root": {"text": "x" * 100001}}, "description_text": "too big"},
    ],
)
def test_a_body_the_editor_could_not_reopen_is_a_422(
    client: TestClient, bad_body: dict[str, object]
) -> None:
    """The model rejects a missing editor state, a state without a root, and text over the caps."""
    response = client.put(f"/api/plans/{PLAN_ID}/description", json=bad_body)

    assert response.status_code == 422


def test_set_plan_description_saves_the_editor_state_and_the_text() -> None:
    """The service writes both columns through `planner.set_plan_description` and returns the stored plan."""
    plan_service, recording_db, collected_plan = _service_with_collected_plan()

    stored_plan = plan_service.set_plan_description(
        plan_id=collected_plan.plan_id,
        plan_description_update=PlanDescriptionUpdate(
            base_description_revision=1,
            description_json=EDITOR_STATE, description_text="Moody pier at dusk"
        ),
    )

    assert recording_db.description_plans[-1].description_text == "Moody pier at dusk"
    assert stored_plan.description_json == EDITOR_STATE
    assert stored_plan.description_text == "Moody pier at dusk"
    assert stored_plan.plan_id == collected_plan.plan_id


@pytest.mark.parametrize("blank_text", ["", "   ", "\n\n"])
def test_a_blank_description_removes_the_description(blank_text: str) -> None:
    """Whitespace is stored as no description, so nothing empty is drawn or printed."""
    plan_service, _, collected_plan = _service_with_collected_plan()

    stored_plan = plan_service.set_plan_description(
        plan_id=collected_plan.plan_id,
        plan_description_update=PlanDescriptionUpdate(
            base_description_revision=1,
            description_json=EDITOR_STATE, description_text=blank_text
        ),
    )

    assert stored_plan.description_json is None
    assert stored_plan.description_text == ""


def test_a_save_from_an_out_of_date_tab_is_refused() -> None:
    """A second save that opened revision 1 after another save made revision 2 is a conflict.

    Two tabs opened the same description. The first tab's save is stored; the
    second tab still names revision 1, so storing it would silently erase the
    first tab's words. The route answers this error with 409.
    """
    plan_service, _, collected_plan = _service_with_collected_plan()
    first_tab_plan = plan_service.set_plan_description(
        plan_id=collected_plan.plan_id,
        plan_description_update=PlanDescriptionUpdate(
            base_description_revision=1,
            description_json=EDITOR_STATE,
            description_text="First tab",
        ),
    )

    with pytest.raises(PlanDescriptionChangedElsewhere):
        plan_service.set_plan_description(
            plan_id=collected_plan.plan_id,
            plan_description_update=PlanDescriptionUpdate(
                base_description_revision=1,
                description_json=EDITOR_STATE,
                description_text="Second tab",
            ),
        )

    assert first_tab_plan.description_revision == 2


def test_set_plan_description_on_a_missing_plan_raises() -> None:
    """An unknown plan id is `PlanNotFound`, which the route answers with 404."""
    plan_service, _, _ = _service_with_collected_plan()

    with pytest.raises(PlanNotFound):
        plan_service.set_plan_description(
            plan_id=MISSING_PLAN_ID,
            plan_description_update=PlanDescriptionUpdate(
                base_description_revision=1,
                description_json=EDITOR_STATE, description_text="hello"
            ),
        )


def test_the_plans_list_leaves_out_the_fields_it_never_shows(
    client: TestClient, fake_plan_service: FakeDescriptionPlanService
) -> None:
    """The list response has no sessions, no description, and only the name of the chosen location, which keeps it small with many plans.

    The plan's own page still gets both from `GET /api/plans/{plan_id}`.
    """
    listed_plan = build_stored_plan(
        plan_id=PLAN_ID,
        person_id=PERSON_ID,
        description_json=EDITOR_STATE,
        description_text="Golden hour portraits",
        shoot_location={
            "shoot_location_id": UUID(int=7),
            "plan_id": PLAN_ID,
            "poi_id": "poi-1",
            "location_name": "Vizcaya",
            "formatted_address": "3251 South Miami Avenue, Miami",
            "latitude": 25.74,
            "longitude": -80.21,
            "photo_url": "https://photos.test/vizcaya.jpg",
            "created_at": "2026-10-14T06:00:00Z",
        },
    )
    fake_plan_service.listed_plans = [listed_plan]

    response = client.get("/api/plans")

    assert response.status_code == 200
    listed_json = response.json()
    assert len(listed_json) == 1
    assert listed_json[0]["plan_id"] == str(PLAN_ID)
    for excluded_field in ("sessions", "description_json", "description_text"):
        assert excluded_field not in listed_json[0]
    assert listed_json[0]["shoot_location"] == {"location_name": "Vizcaya"}
