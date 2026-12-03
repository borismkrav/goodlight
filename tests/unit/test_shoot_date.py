"""Checks that a relative day becomes a calendar date in the city timezone.

Claude stores a day count or a weekday. `resolve_shoot_date` turns
that into `shoot_date` only after a timezone is known, because the city's
date can differ from the server's date. These tests pin `now` so the result
does not depend on the clock.
"""

from datetime import UTC, date, datetime

from backend.plan.shoot_date import resolve_shoot_date
from backend.schemas.models import RelativeDay, ShootSchedule

WEDNESDAY_AFTERNOON_UTC = datetime(
    year=2026, month=10, day=7, hour=15, tzinfo=UTC
)


def test_offset_days_uses_the_destination_date() -> None:
    """Tomorrow is one day after the city's date, not the server's date.

    03:30 UTC on 8 October is still 7 October in New York. An offset of 1
    is 8 October there. The same instant is already 8 October in Lisbon,
    so the same offset is 9 October.
    """
    just_after_midnight_utc = datetime(
        year=2026, month=10, day=8, hour=3, minute=30, tzinfo=UTC
    )
    shoot_schedule = ShootSchedule(relative_day=RelativeDay(offset_days=1))

    new_york_schedule = resolve_shoot_date(
        shoot_schedule=shoot_schedule,
        destination_timezone="America/New_York",
        now=just_after_midnight_utc,
    )
    lisbon_schedule = resolve_shoot_date(
        shoot_schedule=shoot_schedule,
        destination_timezone="Europe/Lisbon",
        now=just_after_midnight_utc,
    )

    assert new_york_schedule.shoot_date == date(year=2026, month=10, day=8)
    assert new_york_schedule.relative_day is None
    assert lisbon_schedule.shoot_date == date(year=2026, month=10, day=9)
    assert lisbon_schedule.relative_day is None


def test_this_weekday_is_the_coming_day_including_today() -> None:
    """`this` is the next time that weekday occurs, and today counts.

    Wednesday 7 October 2026 makes this Saturday 10 October. When the
    destination date is already Saturday, `this` stays that Saturday and
    `next` is seven days later.
    """
    saturday_schedule = ShootSchedule(
        relative_day=RelativeDay(weekday="saturday", occurrence="this")
    )
    next_saturday_schedule = ShootSchedule(
        relative_day=RelativeDay(weekday="saturday", occurrence="next")
    )

    resolved_this_saturday = resolve_shoot_date(
        shoot_schedule=saturday_schedule,
        destination_timezone="America/New_York",
        now=WEDNESDAY_AFTERNOON_UTC,
    )
    resolved_on_saturday = resolve_shoot_date(
        shoot_schedule=saturday_schedule,
        destination_timezone="America/New_York",
        now=datetime(year=2026, month=10, day=10, hour=15, tzinfo=UTC),
    )
    resolved_next_saturday = resolve_shoot_date(
        shoot_schedule=next_saturday_schedule,
        destination_timezone="America/New_York",
        now=datetime(year=2026, month=10, day=10, hour=15, tzinfo=UTC),
    )

    assert resolved_this_saturday.shoot_date == date(year=2026, month=10, day=10)
    assert resolved_this_saturday.relative_day is None
    assert resolved_on_saturday.shoot_date == date(year=2026, month=10, day=10)
    assert resolved_next_saturday.shoot_date == date(year=2026, month=10, day=17)


def test_relative_day_stays_when_the_timezone_is_unknown() -> None:
    """A missing timezone leaves the shape in place.

    The day group is already filled. Asking the user for a calendar date
    would repeat a day they named. The date is computed on a later message
    once a city timezone exists.
    """
    shoot_schedule = ShootSchedule(
        relative_day=RelativeDay(weekday="saturday", occurrence="this")
    )

    unresolved_schedule = resolve_shoot_date(
        shoot_schedule=shoot_schedule,
        destination_timezone=None,
        now=WEDNESDAY_AFTERNOON_UTC,
    )

    assert unresolved_schedule == shoot_schedule
