"""Checks how `PlanService.edit_shoot_schedule` saves a change typed on the Overview tab.

The person changes the subject, the date, or the time with a pencil and presses
Save, so there is no proposal card and no session. These tests use the recording
fakes, so they check which stored function `PlanService` calls, what schedule it
sends, and which changes it refuses. They do not open Postgres.
`database/migrations/planner/functions/R__planner.insert_confirmed_shoot_schedule.sql`
is checked against a real database separately.

The fake clock is `FIXED_NOW`, 2026-10-07 15:00 UTC, which is 16:00 in Lisbon,
the city of the test plan. The test plan's schedule is architecture in Lisbon
on `RESOLVED_TOMORROW` (2026-10-08) from 16:00 to 18:00.
"""

from datetime import date, time

import pytest

from backend.plan.plan_service import (
    PlanService,
    ReplyRejected,
    ScheduleChangeRejected,
)
from backend.schemas.models import (
    AddressSuggestion,
    PlaceAddress,
    Plan,
    ShootSchedule,
    ShootScheduleChange,
    SunWindow,
)
from tests.unit.plan_service_support import (
    PLAN_ID,
    RESOLVED_TOMORROW,
    RecordingDb,
    RecordingShootSchedule,
    RecordingClaude,
    RecordingPlaceResolution,
    RecordingPlanLocation,
    build_plan_service,
    plan_at_schedule_collected,
)

LISBON_TODAY = date(year=2026, month=10, day=7)


def _confirmed_plan(**plan_fields: object) -> Plan:
    """Return a plan with a confirmed schedule and an approved location stage.

    Args:
        **plan_fields: `Plan` fields that replace these defaults.
    """
    return plan_at_schedule_collected().model_copy(
        update={
            "plan_status": "approved",
            "shoot_schedule_status": "confirmed",
            **plan_fields,
        }
    )


def _service_holding(
    *, plan: Plan, place_resolution: RecordingPlaceResolution | None = None
) -> tuple[PlanService, RecordingDb, list[str]]:
    """Build a plan service whose database holds one stored plan.

    Args:
        plan: The plan the fake database returns.
        place_resolution: The place fake, or None for a new one.

    Returns:
        The service, the fake database, and the shared call order.
    """
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    recording_db.inserted_plans.append(plan)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
        place_resolution=place_resolution,
        recording_plan_location=RecordingPlanLocation(call_order=call_order),
    )
    return plan_service, recording_db, call_order


def test_a_new_subject_is_saved_as_a_confirmed_version_without_a_session() -> None:
    """Only the subject changes: the date, the time, and the city stay as they were."""
    plan_service, recording_db, call_order = _service_holding(plan=_confirmed_plan())

    edited_plan = plan_service.edit_shoot_schedule(
        plan_id=PLAN_ID,
        shoot_schedule_change=ShootScheduleChange(subject="skyline"),
    )

    assert edited_plan.shoot_schedule is not None
    assert edited_plan.shoot_schedule.subject == "skyline"
    assert edited_plan.shoot_schedule.shoot_date == RESOLVED_TOMORROW
    assert edited_plan.shoot_schedule.window_start_local == time(hour=16)
    assert edited_plan.shoot_schedule.window_end_local == time(hour=18)
    assert edited_plan.locality_id == "city-1"
    assert recording_db.confirmed_schedule_edits == [edited_plan]
    assert "insert_confirmed_shoot_schedule" in call_order
    assert "insert_shoot_schedule_proposal" not in call_order
    assert "update_plan" not in call_order


def test_a_new_date_is_saved_with_the_same_time_window() -> None:
    """A later day replaces `shoot_date` and leaves the clock times alone."""
    plan_service, _, _ = _service_holding(plan=_confirmed_plan())
    later_date = date(year=2026, month=11, day=2)

    edited_plan = plan_service.edit_shoot_schedule(
        plan_id=PLAN_ID,
        shoot_schedule_change=ShootScheduleChange(shoot_date=later_date),
    )

    assert edited_plan.shoot_schedule is not None
    assert edited_plan.shoot_schedule.shoot_date == later_date
    assert edited_plan.shoot_schedule.window_start_local == time(hour=16)
    assert edited_plan.shoot_schedule.window_end_local == time(hour=18)


def test_typed_clock_times_replace_a_window_tied_to_the_sun() -> None:
    """A fixed time wins over "30 minutes before golden hour", so the sun window is cleared.

    Keeping the sun window would let the next change of day work the clock
    times out again and overwrite what the person typed.
    """
    sun_tied_schedule = ShootSchedule(
        subject="architecture",
        locality="Lisbon",
        shoot_date=RESOLVED_TOMORROW,
        window_start_local=time(hour=16),
        window_end_local=time(hour=18),
        sun_window=SunWindow(
            sun_event="evening_golden_hour",
            start_offset_minutes=-30,
            end_offset_minutes=30,
            end_offset_from="event_end",
        ),
    )
    plan_service, _, _ = _service_holding(
        plan=_confirmed_plan(shoot_schedule=sun_tied_schedule)
    )

    edited_plan = plan_service.edit_shoot_schedule(
        plan_id=PLAN_ID,
        shoot_schedule_change=ShootScheduleChange(
            window_start_local=time(hour=17, minute=30),
            window_end_local=time(hour=19, minute=15),
        ),
    )

    assert edited_plan.shoot_schedule is not None
    assert edited_plan.shoot_schedule.window_start_local == time(hour=17, minute=30)
    assert edited_plan.shoot_schedule.window_end_local == time(hour=19, minute=15)
    assert edited_plan.shoot_schedule.sun_window is None


def test_a_date_that_has_passed_is_refused() -> None:
    """Saving it would mark the plan `is_past`, and the plan would be read-only at once."""
    plan_service, recording_db, _ = _service_holding(plan=_confirmed_plan())
    yesterday_in_lisbon = date(year=2026, month=10, day=6)

    with pytest.raises(ScheduleChangeRejected, match="already over"):
        plan_service.edit_shoot_schedule(
            plan_id=PLAN_ID,
            shoot_schedule_change=ShootScheduleChange(shoot_date=yesterday_in_lisbon),
        )

    assert recording_db.confirmed_schedule_edits == []


def test_a_window_that_ended_earlier_today_is_refused_and_a_later_one_is_saved() -> None:
    """The shoot city's clock decides: it is 16:00 in Lisbon on the day of the test.

    The same day is allowed while the window is still ahead, so a person can
    move a shoot to this evening.
    """
    plan_service, recording_db, _ = _service_holding(plan=_confirmed_plan())

    with pytest.raises(ScheduleChangeRejected, match="already over"):
        plan_service.edit_shoot_schedule(
            plan_id=PLAN_ID,
            shoot_schedule_change=ShootScheduleChange(
                shoot_date=LISBON_TODAY,
                window_start_local=time(hour=8),
                window_end_local=time(hour=9),
            ),
        )
    assert recording_db.confirmed_schedule_edits == []

    edited_plan = plan_service.edit_shoot_schedule(
        plan_id=PLAN_ID,
        shoot_schedule_change=ShootScheduleChange(
            shoot_date=LISBON_TODAY,
            window_start_local=time(hour=17),
            window_end_local=time(hour=19),
        ),
    )

    assert edited_plan.shoot_schedule is not None
    assert edited_plan.shoot_schedule.shoot_date == LISBON_TODAY


def test_a_change_that_matches_the_stored_schedule_is_refused() -> None:
    """Saving the same subject again would only add an identical version."""
    plan_service, recording_db, _ = _service_holding(plan=_confirmed_plan())

    with pytest.raises(ScheduleChangeRejected, match="nothing to change"):
        plan_service.edit_shoot_schedule(
            plan_id=PLAN_ID,
            shoot_schedule_change=ShootScheduleChange(subject="architecture"),
        )

    assert recording_db.confirmed_schedule_edits == []


def test_a_failed_plan_and_a_plan_searching_for_locations_are_refused() -> None:
    """A failed plan is over, and the cards being built belong to the current schedule."""
    failed_plan = _confirmed_plan(plan_status="failed")
    searching_plan = _confirmed_plan(location_search_in_progress=True)
    for plan in (failed_plan, searching_plan):
        plan_service, recording_db, _ = _service_holding(plan=plan)

        with pytest.raises(ScheduleChangeRejected):
            plan_service.edit_shoot_schedule(
                plan_id=PLAN_ID,
                shoot_schedule_change=ShootScheduleChange(subject="skyline"),
            )

        assert recording_db.confirmed_schedule_edits == []


def test_a_plan_that_has_not_confirmed_its_schedule_is_refused() -> None:
    """A plan still collecting its schedule changes it through the session, not this edit."""
    plan_service, recording_db, _ = _service_holding(
        plan=plan_at_schedule_collected()
    )

    with pytest.raises(ScheduleChangeRejected, match="no confirmed shoot schedule"):
        plan_service.edit_shoot_schedule(
            plan_id=PLAN_ID,
            shoot_schedule_change=ShootScheduleChange(subject="skyline"),
        )

    assert recording_db.confirmed_schedule_edits == []


def test_an_archived_plan_is_refused() -> None:
    """An archived plan is kept for reference only, the same as for a session message."""
    plan_service, recording_db, _ = _service_holding(
        plan=_confirmed_plan(is_archived=True)
    )

    with pytest.raises(ReplyRejected):
        plan_service.edit_shoot_schedule(
            plan_id=PLAN_ID,
            shoot_schedule_change=ShootScheduleChange(subject="skyline"),
        )

    assert recording_db.confirmed_schedule_edits == []


def _vizcaya_address_suggestion() -> AddressSuggestion:
    """Return the suggestion the person picks for Vizcaya Museum in Miami."""
    return AddressSuggestion(
        place_name="Vizcaya Museum and Gardens",
        formatted_address="3251 South Miami Avenue, Miami, Florida 33129, United States",
        latitude=25.7449,
        longitude=-80.2107,
        provider_place_id="W56469108",
        address=PlaceAddress(
            country="United States",
            country_code="US",
            administrative_area_level_1="Florida",
            locality="Miami",
            route="South Miami Avenue",
            street_number="3251",
            postal_code="33129",
        ),
    )


def test_an_entered_address_is_stored_as_the_place_without_a_name_search() -> None:
    """The picked suggestion is stored directly, so the geocoder is never asked about it.

    A search by name could land on another place with the same name, and it
    would cost a request for something the person already chose. The new
    schedule version keeps the subject, the date, and the time, and points at
    the landmark the suggestion was stored as.
    """
    place_resolution = RecordingPlaceResolution()
    plan_service, recording_db, call_order = _service_holding(
        plan=_confirmed_plan(), place_resolution=place_resolution
    )

    entered_plan = plan_service.enter_shoot_location(
        plan_id=PLAN_ID, address_suggestion=_vizcaya_address_suggestion()
    )

    assert entered_plan.shoot_schedule is not None
    assert entered_plan.shoot_schedule.place_name == "Vizcaya Museum and Gardens"
    assert entered_plan.shoot_schedule.locality == "Miami"
    assert entered_plan.shoot_schedule.administrative_area_level_1 == "Florida"
    assert entered_plan.shoot_schedule.subject == "architecture"
    assert entered_plan.locality_id == "picked-city"
    assert entered_plan.poi_id == "picked-poi"
    assert place_resolution.stored_picked_places == [("Vizcaya Museum and Gardens", "Miami")]
    assert place_resolution.calls == []
    assert recording_db.confirmed_schedule_edits == [entered_plan]
    assert "insert_confirmed_shoot_schedule" in call_order


def test_an_entered_address_completes_a_schedule_whose_place_was_not_found() -> None:
    """The person's pick fills the place group, so the schedule is ready to confirm.

    The plan is still collecting its first schedule and has no place, as when
    the geocoder could not find the place named in the session. The address is
    stored as the schedule's place, nothing is confirmed, and Claude is not
    asked another question because no group is missing.
    """
    place_resolution = RecordingPlaceResolution()
    unplaced_plan = plan_at_schedule_collected().model_copy(
        update={
            "shoot_schedule_status": "gathering_schedule",
            "locality_id": None,
            "shoot_schedule": ShootSchedule(
                subject="architecture",
                place_name="Maple Grove Park",
                shoot_date=RESOLVED_TOMORROW,
                window_start_local=time(hour=16),
                window_end_local=time(hour=18),
            ),
        }
    )
    plan_service, recording_db, call_order = _service_holding(
        plan=unplaced_plan, place_resolution=place_resolution
    )

    entered_plan = plan_service.enter_shoot_location(
        plan_id=PLAN_ID, address_suggestion=_vizcaya_address_suggestion()
    )

    assert entered_plan.plan_status == "shoot_schedule"
    assert entered_plan.shoot_schedule_status == "schedule_collected"
    assert entered_plan.locality_id == "picked-city"
    assert entered_plan.shoot_schedule is not None
    assert entered_plan.shoot_schedule.place_name == "Vizcaya Museum and Gardens"
    assert place_resolution.calls == []
    assert recording_db.confirmed_schedule_edits == []
    assert "ask_for_missing_schedule" not in call_order
    assert "update_plan" in call_order


def test_an_entered_address_while_the_schedule_is_gathered_asks_for_the_next_missing_group() -> None:
    """A schedule with no time still gets a question after the person picks the place."""
    unplaced_plan = plan_at_schedule_collected().model_copy(
        update={
            "shoot_schedule_status": "gathering_schedule",
            "locality_id": None,
            "shoot_schedule": ShootSchedule(subject="architecture", shoot_date=RESOLVED_TOMORROW),
        }
    )
    plan_service, _, call_order = _service_holding(plan=unplaced_plan)

    entered_plan = plan_service.enter_shoot_location(
        plan_id=PLAN_ID, address_suggestion=_vizcaya_address_suggestion()
    )

    assert entered_plan.shoot_schedule_status == "gathering_schedule"
    assert entered_plan.follow_up_question == "What do you want to photograph?"
    assert entered_plan.schedule_follow_ups_asked == 1
    assert call_order.count("ask_for_missing_schedule") == 1


def test_an_entered_address_is_refused_while_a_location_search_is_running() -> None:
    """The cards being built belong to the current schedule, so a new place has to wait."""
    plan_service, recording_db, _ = _service_holding(
        plan=_confirmed_plan(location_search_in_progress=True)
    )

    with pytest.raises(ScheduleChangeRejected):
        plan_service.enter_shoot_location(
            plan_id=PLAN_ID, address_suggestion=_vizcaya_address_suggestion()
        )

    assert recording_db.confirmed_schedule_edits == []
