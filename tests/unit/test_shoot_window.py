"""Checks the shoot window helpers that turn clock times into minutes of the shoot day.

The Shoot Day schedule stores minutes counted from midnight on the shoot date.
A wrong rule here would put a 00:30 star-trail block on the morning of the
shoot date instead of the morning after it on a night shoot, or word a block's
times differently in two texts that Claude reads.
"""

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from backend.plan.shoot_window import (
    ShootWindowTimes,
    find_confirmed_shoot_window,
    format_minute_of_shoot_day_as_clock,
    format_minute_range_for_claude,
    format_shoot_window_clock_range,
    minute_of_shoot_day_for_clock_time,
    read_shoot_window,
)
from backend.schemas.models import Plan, ShootSchedule
from tests.unit.plan_service_support import build_stored_plan

EVENING_WINDOW = ShootWindowTimes(start_local=time(hour=16), end_local=time(hour=19))
NIGHT_WINDOW = ShootWindowTimes(start_local=time(hour=23), end_local=time(hour=1))
# A sunset at 00:02 on the night of the shoot date, near the Arctic in summer.
AFTER_MIDNIGHT_WINDOW = ShootWindowTimes(
    start_local=time(hour=0, minute=2),
    end_local=time(hour=0, minute=32),
    starts_next_day=True,
)
REYKJAVIK_ZONE = ZoneInfo("Atlantic/Reykjavik")


def _confirmed_plan_with_window(*, window_start: time | None, window_end: time | None) -> Plan:
    """Build an approved plan whose confirmed schedule has the given window times."""
    return build_stored_plan(
        plan_status="approved",
        shoot_schedule_status="confirmed",
        shoot_schedule=ShootSchedule(
            subject="architecture",
            locality="Miami",
            window_start_local=window_start,
            window_end_local=window_end,
        ),
    )


def test_a_confirmed_plan_gives_its_window_times() -> None:
    """The window is read from the confirmed schedule."""
    plan = _confirmed_plan_with_window(window_start=time(hour=16), window_end=time(hour=19))

    shoot_window = find_confirmed_shoot_window(plan=plan)

    assert shoot_window == EVENING_WINDOW
    assert shoot_window is not None


def test_a_plan_still_collecting_its_schedule_has_no_window() -> None:
    """A new plan has no confirmed schedule, so there is no window to read."""
    assert find_confirmed_shoot_window(plan=build_stored_plan()) is None


def test_a_confirmed_plan_missing_a_window_time_has_no_window() -> None:
    """Both the start and the end are needed to know the span of hours."""
    plan_without_end = _confirmed_plan_with_window(window_start=time(hour=16), window_end=None)
    plan_without_start = _confirmed_plan_with_window(window_start=None, window_end=time(hour=19))

    assert find_confirmed_shoot_window(plan=plan_without_end) is None
    assert find_confirmed_shoot_window(plan=plan_without_start) is None


def test_a_window_that_ends_earlier_in_the_day_than_it_starts_runs_past_midnight() -> None:
    """23:00 to 01:00 ends on the morning after it starts, and 16:00 to 19:00 does not."""
    assert NIGHT_WINDOW.runs_past_midnight() is True
    assert EVENING_WINDOW.runs_past_midnight() is False


@pytest.mark.parametrize(
    ("clock_time", "expected_minute"),
    [
        (time(hour=0), 0),
        (time(hour=16), 960),
        (time(hour=17, minute=30), 1050),
        (time(hour=19), 1140),
    ],
)
def test_on_an_ordinary_window_a_clock_time_is_its_minute_of_the_day(
    clock_time: time, expected_minute: int
) -> None:
    """Without a midnight crossing, 17:30 is minute 1050 of the shoot day."""
    minute_of_shoot_day = minute_of_shoot_day_for_clock_time(
        clock_time=clock_time, shoot_window=EVENING_WINDOW
    )

    assert minute_of_shoot_day == expected_minute


@pytest.mark.parametrize(
    ("clock_time", "expected_minute"),
    [
        (time(hour=23), 1380),
        (time(hour=23, minute=45), 1425),
        (time(hour=0, minute=30), 1470),
        (time(hour=1), 1500),
        (time(hour=22), 2760),
    ],
)
def test_on_a_night_window_a_time_before_the_start_is_the_next_morning(
    clock_time: time, expected_minute: int
) -> None:
    """With a 23:00 to 01:00 window, 00:30 is minute 1470, and any time before 23:00 can only be the next morning."""
    minute_of_shoot_day = minute_of_shoot_day_for_clock_time(
        clock_time=clock_time, shoot_window=NIGHT_WINDOW
    )

    assert minute_of_shoot_day == expected_minute


def test_without_a_window_a_clock_time_is_read_on_the_shoot_date() -> None:
    """With nothing to compare against, 00:30 is minute 30 and not the next morning."""
    minute_of_shoot_day = minute_of_shoot_day_for_clock_time(
        clock_time=time(hour=0, minute=30), shoot_window=None
    )

    assert minute_of_shoot_day == 30


@pytest.mark.parametrize(
    ("minute_of_shoot_day", "expected_clock_text"),
    [
        (0, "00:00"),
        (1020, "17:00"),
        (1050, "17:30"),
        (1440, "00:00"),
        (1500, "01:00"),
        (2880, "00:00"),
    ],
)
def test_a_minute_is_worded_as_the_clock_time_the_person_reads(
    minute_of_shoot_day: int, expected_clock_text: str
) -> None:
    """A minute past midnight reads as the next morning's hour, because people read a clock."""
    clock_text = format_minute_of_shoot_day_as_clock(minute_of_shoot_day=minute_of_shoot_day)

    assert clock_text == expected_clock_text


def test_a_block_is_worded_as_a_dash_range_of_clock_times() -> None:
    """Both texts Claude reads word a block as `17:15-18:00`, including one that crosses midnight."""
    evening_range = format_minute_range_for_claude(
        start_minute_of_shoot_day=1035, end_minute_of_shoot_day=1080
    )
    night_range = format_minute_range_for_claude(
        start_minute_of_shoot_day=1410, end_minute_of_shoot_day=1470
    )

    assert evening_range == "17:15-18:00"
    assert night_range == "23:30-00:30"


def test_a_window_that_starts_the_next_day_is_counted_from_the_next_midnight() -> None:
    """00:02 to 00:32 on the night of 21 June is minute 1442 to 1472 of the shoot day."""
    assert AFTER_MIDNIGHT_WINDOW.runs_past_midnight() is False
    assert AFTER_MIDNIGHT_WINDOW.start_minute_of_shoot_day() == 1442
    assert AFTER_MIDNIGHT_WINDOW.end_minute_of_shoot_day() == 1472


def test_a_clock_time_in_a_window_that_starts_the_next_day_is_on_that_next_day() -> None:
    """A block at 00:15 during a 00:02 sunset window is minute 1455, not minute 15."""
    minute_of_shoot_day = minute_of_shoot_day_for_clock_time(
        clock_time=time(hour=0, minute=15), shoot_window=AFTER_MIDNIGHT_WINDOW
    )

    assert minute_of_shoot_day == 1455


def test_the_window_instants_fall_on_the_night_after_the_shoot_date() -> None:
    """Reykjavik, 21 June: the window runs from 00:02 to 00:32 on 22 June."""
    window_start, window_end = AFTER_MIDNIGHT_WINDOW.build_local_datetimes(
        shoot_date=date(year=2027, month=6, day=21), timezone=REYKJAVIK_ZONE
    )

    assert window_start == datetime(
        year=2027, month=6, day=22, hour=0, minute=2, tzinfo=REYKJAVIK_ZONE
    )
    assert window_end == datetime(
        year=2027, month=6, day=22, hour=0, minute=32, tzinfo=REYKJAVIK_ZONE
    )


def test_a_night_window_ends_on_the_morning_after_it_starts() -> None:
    """23:00 to 01:00 on 21 June ends at 01:00 on 22 June."""
    window_start, window_end = NIGHT_WINDOW.build_local_datetimes(
        shoot_date=date(year=2027, month=6, day=21), timezone=REYKJAVIK_ZONE
    )

    assert window_start.day == 21
    assert window_end == datetime(year=2027, month=6, day=22, hour=1, tzinfo=REYKJAVIK_ZONE)


def test_an_end_equal_to_the_start_is_a_full_day_not_an_empty_window() -> None:
    """09:00 to 09:00 ends at 09:00 the next day, the same as the database's `is_past` reads it."""
    full_day_window = ShootWindowTimes(start_local=time(hour=9), end_local=time(hour=9))

    assert full_day_window.runs_past_midnight() is True
    assert full_day_window.end_minute_of_shoot_day() == 1440 + 540


def test_the_window_wording_says_when_it_starts_after_midnight() -> None:
    """Claude and the person read a note, so 00:02 does not read as the morning of the shoot date."""
    assert format_shoot_window_clock_range(shoot_window=EVENING_WINDOW) == "16:00 to 19:00"
    assert format_shoot_window_clock_range(shoot_window=AFTER_MIDNIGHT_WINDOW) == (
        "00:02 to 00:32 (after midnight, on the night of the shoot date)"
    )


def test_reading_a_schedule_keeps_its_next_day_start() -> None:
    """The marker on the stored schedule reaches the window every reader uses."""
    shoot_schedule = ShootSchedule(
        shoot_date=date(year=2027, month=6, day=21),
        window_start_local=time(hour=0, minute=2),
        window_end_local=time(hour=0, minute=32),
        window_starts_next_day=True,
    )

    assert read_shoot_window(shoot_schedule=shoot_schedule) == AFTER_MIDNIGHT_WINDOW
