"""Checks the Shoot Day tab's routes through FastAPI: the schedule, blocks, and batch time changes.

A fake `TimelineService` stands in for the real one and a fake plan service
approves the plan, so the tests run the real routes, request validation, and
the 404 and 409 mapping with no database. A wrong rule here would show another
person's day, accept a block that ends before it starts, answer 500 where the
screen needs a 404 or a 409 it can show, or let the `/times` path be read as a
block id.
"""

from typing import cast
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.person_dependencies import person_id_from_header
from backend.api.plan_dependencies import plan_service_from_app
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.api.timeline_router import timeline_router, timeline_service_from_app
from backend.plan.plan_service import PlanService
from backend.plan.timeline_service import (
    TimelineEntryNotFound,
    TimelineRejected,
    TimelineService,
)
from backend.schemas.timeline_models import (
    NewTimelineEntry,
    Timeline,
    TimelineEntry,
    TimelineEntryUpdate,
    TimelineStatus,
    TimelineTimeChanges,
)
from tests.unit.plan_service_fake import OwnedPlanService
from tests.unit.timeline_service_fake import build_timeline_entry_row

PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b1")
PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a1")
SHOT_ID = UUID("00000000-0000-0000-0000-0000000000c1")
MISSING_ID = UUID(int=0)
BUSY_ENTRY_ID = UUID(int=7)


def _entry(*, title: str | None = "Arrive", status: TimelineStatus = "accepted") -> TimelineEntry:
    """Return one stored block, an accepted 17:15 to 18:00 activity by default."""
    return build_timeline_entry_row(
        plan_id=PLAN_ID,
        start_minute_of_shoot_day=1035,
        end_minute_of_shoot_day=1080,
        title=title,
        timeline_status=status,
    )


class FakeTimelineRouteService:
    """Returns one row and raises the errors the real service raises.

    Attributes:
        added_entries: Every `NewTimelineEntry` the add route passed on.
        updates: Every `TimelineEntryUpdate` the edit route passed on.
        time_changes: Every `TimelineTimeChanges` the batch route passed on.
    """

    def __init__(self) -> None:
        """Start with no recorded calls."""
        self.added_entries: list[NewTimelineEntry] = []
        self.updates: list[TimelineEntryUpdate] = []
        self.time_changes: list[TimelineTimeChanges] = []

    def list_timeline(self, *, plan_id: UUID) -> Timeline:
        """Return one block."""
        return Timeline(entries=[_entry()])

    def add_timeline_entry(self, *, plan_id: UUID, new_entry: NewTimelineEntry) -> TimelineEntry:
        """Record the block, or refuse the shot `SHOT_ID` as if it were on another plan."""
        if new_entry.shot_id == SHOT_ID:
            raise TimelineRejected(detail="That shot is not on this plan.")
        self.added_entries.append(new_entry)
        return _entry(title=new_entry.title)

    def update_timeline_entry(
        self, *, plan_id: UUID, timeline_entry_id: UUID, entry_update: TimelineEntryUpdate
    ) -> TimelineEntry:
        """Record the edit, or raise for the id of a missing block."""
        if timeline_entry_id == MISSING_ID:
            raise TimelineEntryNotFound
        self.updates.append(entry_update)
        return _entry()

    def set_entry_times(
        self, *, plan_id: UUID, time_changes: TimelineTimeChanges
    ) -> list[TimelineEntry]:
        """Record the batch, or raise for a block id of zeros."""
        for time_change in time_changes.changes:
            if time_change.timeline_entry_id == MISSING_ID:
                raise TimelineEntryNotFound
        self.time_changes.append(time_changes)
        return [_entry() for _ in time_changes.changes]

    def set_timeline_entry_status(
        self, *, plan_id: UUID, timeline_entry_id: UUID, timeline_status: TimelineStatus
    ) -> TimelineEntry:
        """Return the row with the status, or raise for a missing block, or refuse bringing back a busy shot."""
        if timeline_entry_id == MISSING_ID:
            raise TimelineEntryNotFound
        if timeline_entry_id == BUSY_ENTRY_ID:
            raise TimelineRejected(detail="That shot is already on the schedule.")
        return _entry(status=timeline_status)


@pytest.fixture(name="fake_timeline_service")
def fake_timeline_service_fixture() -> FakeTimelineRouteService:
    """Return the fake service the client's routes call."""
    return FakeTimelineRouteService()


@pytest.fixture(name="client")
def client_fixture(fake_timeline_service: FakeTimelineRouteService) -> TestClient:
    """Return a client for an app with only the timeline router and the real error handlers."""
    app = FastAPI()
    register_plan_error_handlers(app)
    app.include_router(router=timeline_router, prefix="/api")
    app.dependency_overrides[timeline_service_from_app] = lambda: cast(
        TimelineService, fake_timeline_service
    )
    app.dependency_overrides[plan_service_from_app] = lambda: cast(
        PlanService, OwnedPlanService(owned_plan_id=PLAN_ID)
    )
    app.dependency_overrides[person_id_from_header] = lambda: PERSON_ID
    return TestClient(app)


def _times_body(
    *,
    timeline_entry_id: UUID,
    start_minute_of_shoot_day: int = 1050,
    end_minute_of_shoot_day: int = 1080,
) -> dict[str, object]:
    """Return the JSON of a batch with one block change."""
    return {
        "changes": [
            {
                "timeline_entry_id": str(timeline_entry_id),
                "start_minute_of_shoot_day": start_minute_of_shoot_day,
                "end_minute_of_shoot_day": end_minute_of_shoot_day,
            }
        ]
    }


def test_the_schedule_is_returned_with_its_blocks_in_minutes(
    client: TestClient,
) -> None:
    """The tab reads the plan's blocks from one GET, with times as minutes of the shoot day."""
    response = client.get(f"/api/plans/{PLAN_ID}/timeline")

    assert response.status_code == 200
    body = response.json()
    assert body["entries"][0]["title"] == "Arrive"
    assert body["entries"][0]["start_minute_of_shoot_day"] == 1035
    assert body["entries"][0]["end_minute_of_shoot_day"] == 1080
    assert body["entries"][0]["is_locked"] is False


def test_a_plan_of_someone_else_is_a_404(client: TestClient) -> None:
    """The day of a plan the caller does not own is reported as missing."""
    response = client.get(f"/api/plans/{uuid4()}/timeline")

    assert response.status_code == 404


def test_adding_an_activity_sends_the_minutes_and_kind_to_the_service(
    client: TestClient, fake_timeline_service: FakeTimelineRouteService
) -> None:
    """The body's fields reach the service as a `NewTimelineEntry`, with the title stripped."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/timeline",
        json={
            "title": "  Set up  ",
            "start_minute_of_shoot_day": 1035,
            "end_minute_of_shoot_day": 1080,
            "entry_kind": "lighting_setup",
        },
    )

    assert response.status_code == 200
    added_entry = fake_timeline_service.added_entries[0]
    assert added_entry.title == "Set up"
    assert added_entry.start_minute_of_shoot_day == 1035
    assert added_entry.entry_kind == "lighting_setup"


def test_adding_a_setup_block_may_leave_out_the_end(
    client: TestClient, fake_timeline_service: FakeTimelineRouteService
) -> None:
    """A drop from the palette sends only the start, and the service picks the length."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/timeline",
        json={
            "entry_kind": "shot_setup",
            "shot_setup_id": str(uuid4()),
            "start_minute_of_shoot_day": 1020,
        },
    )

    assert response.status_code == 200
    added_entry = fake_timeline_service.added_entries[0]
    assert added_entry.end_minute_of_shoot_day is None


def test_a_block_ending_before_it_starts_is_a_422(client: TestClient) -> None:
    """The model rejects it before the service runs."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/timeline",
        json={
            "title": "Backwards",
            "entry_kind": "travel",
            "start_minute_of_shoot_day": 1080,
            "end_minute_of_shoot_day": 1020,
        },
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "bad_body",
    [
        {"title": "   ", "entry_kind": "travel", "start_minute_of_shoot_day": 1020},
        {"entry_kind": "party", "title": "Party", "start_minute_of_shoot_day": 1020},
        {"entry_kind": "shot", "start_minute_of_shoot_day": 1020},
        {"entry_kind": "travel", "title": "Drive", "start_minute_of_shoot_day": 2885},
    ],
)
def test_a_body_that_does_not_fit_its_kind_or_the_schedule_is_a_422(
    client: TestClient, bad_body: dict[str, object]
) -> None:
    """A blank title, an unknown kind, a shot block with no shot, and a minute past the schedule never reach the service."""
    response = client.post(f"/api/plans/{PLAN_ID}/timeline", json=bad_body)

    assert response.status_code == 422


def test_a_shot_of_another_plan_is_a_409_with_the_reason(client: TestClient) -> None:
    """The screen shows the service's sentence."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/timeline",
        json={
            "entry_kind": "shot",
            "shot_id": str(SHOT_ID),
            "start_minute_of_shoot_day": 1020,
        },
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "That shot is not on this plan."}


def test_an_edit_reaches_the_service_with_only_the_fields_that_were_sent(
    client: TestClient, fake_timeline_service: FakeTimelineRouteService
) -> None:
    """The service tells a sent field from a left-out one with `model_fields_set`."""
    response = client.patch(
        f"/api/plans/{PLAN_ID}/timeline/{uuid4()}",
        json={"is_locked": True, "end_minute_of_shoot_day": 1100},
    )

    assert response.status_code == 200
    assert fake_timeline_service.updates[0].model_fields_set == {
        "is_locked",
        "end_minute_of_shoot_day",
    }


def test_an_edit_of_a_missing_block_is_a_404(client: TestClient) -> None:
    """`TimelineEntryNotFound` becomes a 404 with a fixed message."""
    response = client.patch(
        f"/api/plans/{PLAN_ID}/timeline/{MISSING_ID}", json={"title": "Renamed"}
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "timeline entry not found"}


def test_a_batch_of_time_changes_reaches_the_service_and_returns_the_changed_blocks(
    client: TestClient, fake_timeline_service: FakeTimelineRouteService
) -> None:
    """A drag or a ripple is one PUT, and `/times` is not read as a block id."""
    entry_id = uuid4()

    response = client.put(
        f"/api/plans/{PLAN_ID}/timeline/times", json=_times_body(timeline_entry_id=entry_id)
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    sent_change = fake_timeline_service.time_changes[0].changes[0]
    assert sent_change.timeline_entry_id == entry_id
    assert sent_change.start_minute_of_shoot_day == 1050


@pytest.mark.parametrize(
    "bad_body",
    [
        {"changes": []},
        {
            "changes": [
                {
                    "timeline_entry_id": str(uuid4()),
                    "start_minute_of_shoot_day": 1080,
                    "end_minute_of_shoot_day": 1080,
                }
            ]
        },
    ],
)
def test_an_empty_batch_or_a_change_that_ends_before_it_starts_is_a_422(
    client: TestClient, bad_body: dict[str, object]
) -> None:
    """The model rejects both before the service runs."""
    response = client.put(f"/api/plans/{PLAN_ID}/timeline/times", json=bad_body)

    assert response.status_code == 422


def test_a_batch_naming_a_missing_block_is_a_404(client: TestClient) -> None:
    """A block id that is not on the plan is a 404 with a fixed message."""
    missing_block_response = client.put(
        f"/api/plans/{PLAN_ID}/timeline/times", json=_times_body(timeline_entry_id=MISSING_ID)
    )

    assert missing_block_response.status_code == 404
    assert missing_block_response.json() == {"detail": "timeline entry not found"}


def test_a_status_change_returns_the_row(client: TestClient) -> None:
    """Accept and Unschedule both post a status and get the changed row back."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/timeline/{uuid4()}/status",
        json={"timeline_status": "removed"},
    )

    assert response.status_code == 200
    assert response.json()["timeline_status"] == "removed"


def test_a_status_change_of_a_missing_block_is_a_404(client: TestClient) -> None:
    """A block id that is not on the plan is reported as missing."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/timeline/{MISSING_ID}/status",
        json={"timeline_status": "accepted"},
    )

    assert response.status_code == 404


def test_bringing_back_a_block_whose_shot_is_busy_is_a_409(client: TestClient) -> None:
    """The service's sentence reaches the screen."""
    response = client.post(
        f"/api/plans/{PLAN_ID}/timeline/{BUSY_ENTRY_ID}/status",
        json={"timeline_status": "accepted"},
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "That shot is already on the schedule."}
