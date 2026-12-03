"""Tests for the plan's sessions: creating them, and the read-only rules.

A plan has one session from the start, and the user can open as many more as they
like. Every session is the same kind of session. These tests use the fakes from
`plan_service_support`, so they do not open Postgres or call Claude.
"""

import pytest

from backend.agent.agent_service import SessionNotFound
from backend.plan.plan_service import PlanService, ReplyRejected
from tests.unit.plan_service_support import (
    SESSION_ID,
    OTHER_SESSION_ID,
    SCOUT_SESSION_ID,
    RecordingClaude,
    RecordingDb,
    RecordingShootSchedule,
    build_plan_service,
    plan_at_schedule_collected,
)


def _service_with_plan_at(
    *, plan_status: str, scout_session_exists: bool
) -> tuple[PlanService, RecordingDb, list[str]]:
    """Build a plan service holding one plan at the given stage.

    A plan at `shoot_schedule` has a collected, unconfirmed schedule. A plan at
    any later stage has a confirmed schedule.

    Args:
        plan_status: The stage the stored plan is in.
        scout_session_exists: Whether the plan already has a scout session.

    Returns:
        The service, the fake database, and the shared call order.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    recording_db.scout_session_exists = scout_session_exists
    schedule_status = "schedule_collected" if plan_status == "shoot_schedule" else "confirmed"
    stored_plan = plan_at_schedule_collected().model_copy(
        update={"plan_status": plan_status, "shoot_schedule_status": schedule_status}
    )
    recording_db.inserted_plans.append(stored_plan)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
    )
    return plan_service, recording_db, call_order


def test_new_session_is_inserted_every_time_and_starts_as_new_session() -> None:
    """Pressing New adds a session named `New Session`, however many sessions exist."""
    plan_service, recording_db, call_order = _service_with_plan_at(
        plan_status="draft_submitted", scout_session_exists=True
    )
    plan_id = recording_db.inserted_plans[0].plan_id

    new_session = plan_service.create_session(plan_id=plan_id)

    assert call_order.count("insert_plan_session") == 1
    assert new_session.session_name == "New Session"
    assert new_session.plan_id == plan_id


def test_a_session_can_be_created_with_the_scout_locations_name() -> None:
    """The Scout locations button names the session the search runs in."""
    plan_service, recording_db, _ = _service_with_plan_at(
        plan_status="location_scouting", scout_session_exists=False
    )
    plan_id = recording_db.inserted_plans[0].plan_id

    scout_session = plan_service.create_session(
        plan_id=plan_id, session_name="  Scout Locations "
    )

    assert scout_session.session_name == "Scout Locations"


def test_a_session_can_be_created_at_any_stage() -> None:
    """A new session is never blocked and assumes nothing about the plan's stage."""
    plan_service, recording_db, _ = _service_with_plan_at(
        plan_status="shoot_schedule", scout_session_exists=False
    )
    plan_id = recording_db.inserted_plans[0].plan_id

    new_session = plan_service.create_session(plan_id=plan_id)

    assert new_session.session_id == SCOUT_SESSION_ID


def test_a_session_is_not_created_with_a_blank_name() -> None:
    """A name that is empty after trimming never reaches the database."""
    plan_service, recording_db, call_order = _service_with_plan_at(
        plan_status="location_scouting", scout_session_exists=False
    )
    plan_id = recording_db.inserted_plans[0].plan_id

    with pytest.raises(ValueError):
        plan_service.create_session(plan_id=plan_id, session_name="   ")

    assert "insert_plan_session" not in call_order


def test_a_session_is_not_created_on_an_archived_plan() -> None:
    """An archived plan is a read-only record."""
    plan_service, recording_db, call_order = _service_with_plan_at(
        plan_status="approved", scout_session_exists=False
    )
    plan_id = recording_db.inserted_plans[0].plan_id
    recording_db.inserted_plans[0] = recording_db.inserted_plans[0].model_copy(
        update={"is_archived": True}
    )

    with pytest.raises(ReplyRejected):
        plan_service.create_session(plan_id=plan_id)

    assert "insert_plan_session" not in call_order


def test_archived_session_rejects_a_reply_before_any_model_call() -> None:
    """An archived session takes no reply, even while the schedule is being collected."""
    plan_service, recording_db, call_order = _service_with_plan_at(
        plan_status="shoot_schedule", scout_session_exists=True
    )
    recording_db.archived_session_ids.add(SESSION_ID)
    plan_id = recording_db.inserted_plans[0].plan_id

    with pytest.raises(ReplyRejected):
        plan_service.load_plan_for_message(plan_id=plan_id, session_id=SESSION_ID)

    assert "reload_session" not in call_order


def test_every_session_takes_a_reply_while_it_is_open() -> None:
    """No session is special: both sessions of the plan pass the same checks."""
    plan_service, recording_db, _ = _service_with_plan_at(
        plan_status="approved", scout_session_exists=True
    )
    plan_id = recording_db.inserted_plans[0].plan_id

    for session_id in (SESSION_ID, SCOUT_SESSION_ID):
        loaded_plan = plan_service.load_plan_for_message(
            plan_id=plan_id, session_id=session_id
        )

        assert loaded_plan.plan_id == plan_id


def test_a_running_location_search_rejects_a_reply_in_every_session() -> None:
    """The search flag is on the plan row, so it blocks every session of the plan."""
    plan_service, recording_db, _ = _service_with_plan_at(
        plan_status="location_scouting", scout_session_exists=True
    )
    plan_id = recording_db.inserted_plans[0].plan_id
    recording_db.inserted_plans[0] = recording_db.inserted_plans[0].model_copy(
        update={"location_search_in_progress": True}
    )

    for session_id in (SESSION_ID, SCOUT_SESSION_ID):
        with pytest.raises(ReplyRejected):
            plan_service.load_plan_for_message(plan_id=plan_id, session_id=session_id)


def test_a_reply_in_another_plans_session_is_reported_as_missing() -> None:
    """An id that is not on the plan is a 404, not a reply."""
    plan_service, recording_db, _ = _service_with_plan_at(
        plan_status="approved", scout_session_exists=True
    )
    plan_id = recording_db.inserted_plans[0].plan_id

    with pytest.raises(SessionNotFound):
        plan_service.load_plan_for_message(plan_id=plan_id, session_id=OTHER_SESSION_ID)


def test_the_location_search_can_run_in_any_session() -> None:
    """The search no longer needs a session of a special type."""
    plan_service, recording_db, call_order = _service_with_plan_at(
        plan_status="location_scouting", scout_session_exists=True
    )
    plan_id = recording_db.inserted_plans[0].plan_id

    plan_service.build_location_options(plan_id=plan_id, session_id=SESSION_ID)

    assert "build_location_options" in call_order
