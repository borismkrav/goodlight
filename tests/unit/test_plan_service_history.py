"""Checks how `PlanService` moves between schedule versions.

A plan is not set in stone. The user can go back to an earlier confirmed
version. Each change adds a row in the database and keeps the earlier ones.
Scouting a different location is checked in `test_plan_service_location_cards.py`. These tests use the recording
fakes, so they check which stored functions `PlanService` calls and what it
returns. They do not open Postgres. The stored functions are checked against a
real database separately. Schedule changes from a session are checked in
`test_plan_service_proposals.py`.
"""

from datetime import UTC, datetime
from uuid import UUID

import pytest

from backend.plan.plan_service import PlanService, ReplyRejected
from backend.schemas.models import (
    Plan,
    ShootLocation,
    ShootScheduleLocationEntry,
)
from tests.unit.plan_service_support import (
    SESSION_ID,
    PLAN_ID,
    SHOOT_LOCATION_ID,
    SHOOT_SCHEDULE_ID,
    SHOOT_SCHEDULE_LOCATION_ID,
    RecordingClaude,
    RecordingDb,
    RecordingShootSchedule,
    build_plan_service,
    plan_at_schedule_collected,
)

STORED_AT = datetime(year=2026, month=10, day=7, tzinfo=UTC)


def _vizcaya() -> ShootLocation:
    """Return the location the approved plans in these tests hold."""
    return ShootLocation(
        shoot_location_id=SHOOT_LOCATION_ID,
        plan_id=PLAN_ID,
        poi_id="poi-1",
        location_name="Vizcaya",
        latitude=25.74,
        longitude=-80.21,
        created_at=STORED_AT,
    )


def _approved_plan() -> Plan:
    """Return a plan whose schedule is confirmed and whose location is approved."""
    return plan_at_schedule_collected().model_copy(
        update={
            "plan_status": "approved",
            "shoot_schedule_status": "confirmed",
            "schedule_confirmed_at": STORED_AT,
            "shoot_location": _vizcaya(),
            "location_approved_at": STORED_AT,
        }
    )


def _service_holding(
    *, plan: Plan, shoot_schedule: RecordingShootSchedule | None = None
) -> tuple[PlanService, RecordingDb, list[str]]:
    """Build a plan service whose database holds one stored plan.

    Args:
        plan: The plan the fake database returns.
        shoot_schedule: The schedule fake. A new one is built when omitted.

    Returns:
        The service, the fake database, and the shared call order.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    recording_db.inserted_plans.append(plan)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=shoot_schedule or RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )
    return plan_service, recording_db, call_order


def _history_entry(
    *,
    pairing_id: str,
    plan_association: str,
    schedule_status: str,
) -> ShootScheduleLocationEntry:
    """Return one history row for the plan.

    Args:
        pairing_id: The last digits of the pairing id.
        plan_association: `current` or `previous`.
        schedule_status: The status of the row's schedule version.
    """
    return ShootScheduleLocationEntry(
        shoot_schedule_location_id=UUID(f"00000000-0000-0000-0000-0000000000{pairing_id}"),
        plan_id=PLAN_ID,
        plan_association=plan_association,
        stage="approved",
        created_at=STORED_AT,
        shoot_schedule_id=SHOOT_SCHEDULE_ID,
        shoot_schedule_status=schedule_status,
    )


def test_history_lists_the_current_and_confirmed_versions_only() -> None:
    """Discarded and failed versions are a record, not something to go back to."""
    plan_service, recording_db, _ = _service_holding(plan=_approved_plan())
    recording_db.history_entries = [
        _history_entry(pairing_id="f1", plan_association="current", schedule_status="confirmed"),
        _history_entry(pairing_id="f2", plan_association="previous", schedule_status="rejected"),
        _history_entry(pairing_id="f3", plan_association="previous", schedule_status="failed"),
        _history_entry(pairing_id="f4", plan_association="previous", schedule_status="confirmed"),
    ]

    listed_entries = plan_service.list_shoot_schedule_locations(plan_id=PLAN_ID)

    assert [entry.shoot_schedule_location_id.hex[-2:] for entry in listed_entries] == [
        "f1",
        "f4",
    ]


def test_restoring_an_earlier_version_makes_it_current() -> None:
    """The chosen pairing comes back with its own schedule and location."""
    restorable_pairing_id = UUID("00000000-0000-0000-0000-0000000000f4")
    plan_service, recording_db, _ = _service_holding(plan=_approved_plan())
    recording_db.restorable_pairing_ids.add(restorable_pairing_id)

    restored_session = plan_service.restore_shoot_schedule_location(
        plan_id=PLAN_ID,
        session_id=SESSION_ID,
        shoot_schedule_location_id=restorable_pairing_id,
    )

    assert recording_db.restored_pairing_ids == [restorable_pairing_id]
    assert restored_session.plan.plan_id == PLAN_ID


def test_restoring_a_version_that_cannot_be_restored_is_rejected() -> None:
    """A rejected version, another plan's pairing, or the current one is refused."""
    plan_service, recording_db, _ = _service_holding(plan=_approved_plan())

    with pytest.raises(ReplyRejected):
        plan_service.restore_shoot_schedule_location(
            plan_id=PLAN_ID,
            session_id=SESSION_ID,
            shoot_schedule_location_id=SHOOT_SCHEDULE_LOCATION_ID,
        )

    assert recording_db.restored_pairing_ids == []


def test_restoring_is_rejected_while_a_location_search_runs() -> None:
    """Switching the current version under a running search would orphan its cards."""
    searching_plan = _approved_plan().model_copy(
        update={"location_search_in_progress": True}
    )
    plan_service, recording_db, call_order = _service_holding(plan=searching_plan)
    recording_db.restorable_pairing_ids.add(SHOOT_SCHEDULE_LOCATION_ID)

    with pytest.raises(ReplyRejected):
        plan_service.restore_shoot_schedule_location(
            plan_id=PLAN_ID,
            session_id=SESSION_ID,
            shoot_schedule_location_id=SHOOT_SCHEDULE_LOCATION_ID,
        )

    assert "restore_shoot_schedule_location" not in call_order
