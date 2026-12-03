"""Checks the JSON body of `PATCH /api/plans/{plan_id}/shoot-schedule`.

`EditShootScheduleBody` is the edge that stops a request that would save
nothing, or half a time window, before `PlanService` runs. These tests build the
body directly, because the rules live on the model and not in the route.
"""

from datetime import date, time

import pytest
from pydantic import ValidationError

from backend.api.plan_router import EditShootScheduleBody


def test_a_body_with_one_field_becomes_a_change_holding_only_that_field() -> None:
    """A subject with surrounding spaces is trimmed, and every other field stays null."""
    body = EditShootScheduleBody(subject="  skyline  ")

    shoot_schedule_change = body.to_shoot_schedule_change()

    assert shoot_schedule_change.subject == "skyline"
    assert shoot_schedule_change.shoot_date is None
    assert shoot_schedule_change.window_start_local is None
    assert shoot_schedule_change.window_end_local is None


def test_the_date_and_both_clock_times_are_read_from_text() -> None:
    """The browser sends "2026-11-02" and "17:30", and the body parses them."""
    body = EditShootScheduleBody.model_validate(
        {
            "shoot_date": "2026-11-02",
            "window_start_local": "17:30",
            "window_end_local": "19:00",
        }
    )

    assert body.shoot_date == date(year=2026, month=11, day=2)
    assert body.window_start_local == time(hour=17, minute=30)
    assert body.window_end_local == time(hour=19)


def test_a_body_with_no_field_is_rejected() -> None:
    """An empty body would save an identical version."""
    with pytest.raises(ValidationError, match="at least one field"):
        EditShootScheduleBody()


def test_a_blank_subject_is_rejected() -> None:
    """A blank subject must not erase the stored one."""
    with pytest.raises(ValidationError):
        EditShootScheduleBody(subject="   ")


def test_one_clock_time_without_the_other_is_rejected() -> None:
    """The start and the end are one window, so half a window is not stored."""
    with pytest.raises(ValidationError, match="together"):
        EditShootScheduleBody(window_start_local=time(hour=17))
    with pytest.raises(ValidationError, match="together"):
        EditShootScheduleBody(window_end_local=time(hour=19))
