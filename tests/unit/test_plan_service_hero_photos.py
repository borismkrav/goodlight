"""Checks the hero photos on a plan: stored at confirm and when the cards are built, toggle saved.

The plan screen shows a city photo or the chosen location's photo. `PlanService`
asks the location service to store the photos when the schedule is confirmed or the
cards are built, and saves the toggle on the plan row. Reading the photos back is
the job of `planner.plans_with_current_pairing`, which joins them to the plan row,
so it is not a Python step to test here.
"""

import pytest

from backend.plan.plan_service import PlanNotFound
from tests.unit.plan_service_support import (
    SESSION_ID,
    MISSING_PLAN_ID,
    SCOUT_SESSION_ID,
    RecordingClaude,
    RecordingDb,
    RecordingPlanLocation,
    RecordingShootSchedule,
    build_plan_service,
    plan_at_schedule_collected,
)


def _service_with_collected_plan():
    """Build a plan service over one plan at `schedule_collected`, and return its fakes."""
    call_order: list[str] = []
    recording_db = RecordingDb(call_order=call_order)
    collected_plan = plan_at_schedule_collected()
    recording_db.inserted_plans.append(collected_plan)
    recording_plan_location = RecordingPlanLocation(call_order=call_order)
    plan_service = build_plan_service(
        recording_claude=RecordingClaude(call_order=call_order),
        shoot_schedule=RecordingShootSchedule(call_order=call_order),
        recording_db=recording_db,
        recording_plan_location=recording_plan_location,
    )
    return plan_service, recording_plan_location, recording_db, collected_plan


def test_confirm_stores_the_hero_photos_once() -> None:
    """Confirming the schedule stores the photos once, and the plan moves to location scouting."""
    plan_service, recording_plan_location, _, collected_plan = (
        _service_with_collected_plan()
    )

    session = plan_service.confirm_shoot_schedule(
        plan_id=collected_plan.plan_id, session_id=SESSION_ID
    )

    assert recording_plan_location.cached_photo_plan_ids == [collected_plan.plan_id]
    assert session.plan.plan_status == "location_scouting"
    assert session.plan.shoot_schedule_status == "confirmed"
    assert session.plan.schedule_confirmed_at is not None
    assert session.plan.photo_display_mode == "city"


def test_build_location_options_stores_the_hero_photos_again() -> None:
    """A retry of the search also retries a photo lookup that failed at confirm."""
    plan_service, recording_plan_location, _, collected_plan = (
        _service_with_collected_plan()
    )
    plan_service.confirm_shoot_schedule(plan_id=collected_plan.plan_id, session_id=SESSION_ID)

    plan_service.build_location_options(
        plan_id=collected_plan.plan_id, session_id=SCOUT_SESSION_ID
    )

    assert recording_plan_location.cached_photo_plan_ids == [collected_plan.plan_id] * 2


def test_set_photo_display_mode_saves_the_mode() -> None:
    """The toggle writes the mode on the plan row and returns the plan with it."""
    plan_service, _, recording_db, collected_plan = _service_with_collected_plan()
    plan_service.confirm_shoot_schedule(plan_id=collected_plan.plan_id, session_id=SESSION_ID)

    stored_plan = plan_service.set_plan_photo_display_mode(
        plan_id=collected_plan.plan_id, photo_display_mode="location"
    )

    assert recording_db.photo_mode_plans[-1].photo_display_mode == "location"
    assert stored_plan.photo_display_mode == "location"


def test_set_photo_display_mode_on_a_missing_plan_raises() -> None:
    """An unknown plan id is `PlanNotFound`, which the route answers with 404."""
    plan_service, _, _, _ = _service_with_collected_plan()

    with pytest.raises(PlanNotFound):
        plan_service.set_plan_photo_display_mode(
            plan_id=MISSING_PLAN_ID, photo_display_mode="location"
        )


def test_set_photo_display_mode_accepts_the_custom_choice() -> None:
    """`custom` is a stored mode, so the toggle's third button saves like the other two."""
    plan_service, _, recording_db, collected_plan = _service_with_collected_plan()
    plan_service.confirm_shoot_schedule(plan_id=collected_plan.plan_id, session_id=SESSION_ID)

    stored_plan = plan_service.set_plan_photo_display_mode(
        plan_id=collected_plan.plan_id, photo_display_mode="custom"
    )

    assert recording_db.photo_mode_plans[-1].photo_display_mode == "custom"
    assert stored_plan.photo_display_mode == "custom"


def test_a_plan_without_a_custom_picture_has_no_custom_image_url() -> None:
    """The URL is built from the stored time, so no time means no URL."""
    plan_service, _, _, collected_plan = _service_with_collected_plan()

    stored_plan = plan_service.get_plan(plan_id=collected_plan.plan_id)

    assert stored_plan.custom_image_updated_at is None
    assert stored_plan.custom_image_url is None
