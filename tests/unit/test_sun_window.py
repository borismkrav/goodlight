"""Checks `resolve_sun_window`, which turns a window tied to a sun event into clock times.

The expected times come from Astral for central Lisbon on the plan date the
other tests use, 2026-10-08: evening golden hour runs from 18:33:52 to
19:25:25, sunset is at 19:08:27, and evening blue hour ends at 19:35:32, all
in Europe/Lisbon time.
"""

from datetime import date, time

import pytest
from pydantic import ValidationError

from backend.plan.sun_window import resolve_sun_window
from backend.schemas.models import ShootSchedule, SunWindow
from tests.unit.plan_service_support import RESOLVED_TOMORROW

LISBON_LATITUDE = 38.72
LISBON_LONGITUDE = -9.14

GOLDEN_HOUR_WITH_HALF_AN_HOUR_EACH_SIDE = SunWindow(
    sun_event="evening_golden_hour",
    start_offset_minutes=-30,
    end_offset_minutes=30,
    end_offset_from="event_end",
)


def _resolve_in_lisbon(*, shoot_schedule: ShootSchedule) -> ShootSchedule:
    """Work the sun window out at central Lisbon."""
    return resolve_sun_window(
        shoot_schedule=shoot_schedule,
        latitude=LISBON_LATITUDE,
        longitude=LISBON_LONGITUDE,
        timezone_name="Europe/Lisbon",
    ).shoot_schedule


def test_the_window_starts_before_the_event_starts_and_ends_after_it_ends() -> None:
    """"30 min before evening golden hour, end 30 min after" becomes 18:03 to 19:55.

    The seconds are cut off, and the sun window stays so a later change of
    day can work the times out again.
    """
    shoot_schedule = ShootSchedule(
        shoot_date=RESOLVED_TOMORROW, sun_window=GOLDEN_HOUR_WITH_HALF_AN_HOUR_EACH_SIDE
    )

    resolved_schedule = _resolve_in_lisbon(shoot_schedule=shoot_schedule)

    assert resolved_schedule.window_start_local == time(hour=18, minute=3)
    assert resolved_schedule.window_end_local == time(hour=19, minute=55)
    assert resolved_schedule.sun_window == GOLDEN_HOUR_WITH_HALF_AN_HOUR_EACH_SIDE


def test_both_offsets_of_a_single_moment_count_from_that_moment() -> None:
    """Sunset has no end, so "an hour around sunset" is 18:38 to 19:38."""
    shoot_schedule = ShootSchedule(
        shoot_date=RESOLVED_TOMORROW,
        sun_window=SunWindow(
            sun_event="sunset",
            start_offset_minutes=-30,
            end_offset_minutes=30,
            end_offset_from="event_end",
        ),
    )

    resolved_schedule = _resolve_in_lisbon(shoot_schedule=shoot_schedule)

    assert resolved_schedule.window_start_local == time(hour=18, minute=38)
    assert resolved_schedule.window_end_local == time(hour=19, minute=38)


def test_a_sunset_window_covers_evening_golden_hour_through_evening_blue_hour() -> None:
    """A bare "sunset shoot" is 18:33 to 19:35, the light a person means, not the 19:08 moment.

    Golden hour starts at 18:33:52 and blue hour ends at 19:35:32. Counted
    from the moment, offsets 0 and 0 have no length, and every screen showed
    that window as 24 hours.
    """
    shoot_schedule = ShootSchedule(
        shoot_date=RESOLVED_TOMORROW,
        sun_window=SunWindow(
            sun_event="sunset",
            start_offset_minutes=0,
            end_offset_minutes=0,
            end_offset_from="event_end",
        ),
    )

    resolved_schedule = _resolve_in_lisbon(shoot_schedule=shoot_schedule)

    assert resolved_schedule.window_start_local == time(hour=18, minute=33)
    assert resolved_schedule.window_end_local == time(hour=19, minute=35)


def test_a_sunrise_window_covers_morning_blue_hour_through_morning_golden_hour() -> None:
    """A sunrise shoot in New York on the clock-change day runs 06:41 to 07:44.

    Morning blue hour starts at 06:41:51 and morning golden hour ends at
    07:44:55, in daylight saving time, which starts at 02:00 that morning.
    """
    shoot_schedule = ShootSchedule(
        shoot_date=date(year=2027, month=3, day=14),
        sun_window=SunWindow(
            sun_event="sunrise",
            start_offset_minutes=0,
            end_offset_minutes=0,
            end_offset_from="event_end",
        ),
    )

    resolved_schedule = resolve_sun_window(
        shoot_schedule=shoot_schedule,
        latitude=40.78,
        longitude=-73.97,
        timezone_name="America/New_York",
    ).shoot_schedule

    assert resolved_schedule.window_start_local == time(hour=6, minute=41)
    assert resolved_schedule.window_end_local == time(hour=7, minute=44)


def test_a_window_that_would_end_before_it_starts_is_cleared_with_a_reason() -> None:
    """An hour after golden hour starts until an hour before it ends has no length in Lisbon.

    Golden hour lasts 52 minutes that evening, so the end (18:25) is before
    the start (19:33). Storing it would show a window of almost 24 hours.
    """
    shoot_schedule = ShootSchedule(
        shoot_date=RESOLVED_TOMORROW,
        sun_window=SunWindow(
            sun_event="evening_golden_hour",
            start_offset_minutes=60,
            end_offset_minutes=-60,
            end_offset_from="event_end",
        ),
    )

    resolved_sun_window = resolve_sun_window(
        shoot_schedule=shoot_schedule,
        latitude=LISBON_LATITUDE,
        longitude=LISBON_LONGITUDE,
        timezone_name="Europe/Lisbon",
    )

    assert resolved_sun_window.shoot_schedule.sun_window is None
    assert resolved_sun_window.shoot_schedule.window_start_local is None
    assert resolved_sun_window.unavailable_reason is not None


def test_an_end_counted_from_the_shoot_start_ignores_when_the_event_ends() -> None:
    """"Start 30 min before evening golden hour, finish 2 hours later" is 18:03 to 20:03.

    The end is the shoot start (18:03:52) plus 120 minutes, so it does not
    depend on golden hour ending at 19:25.
    """
    shoot_schedule = ShootSchedule(
        shoot_date=RESOLVED_TOMORROW,
        sun_window=SunWindow(
            sun_event="evening_golden_hour",
            start_offset_minutes=-30,
            end_offset_minutes=120,
            end_offset_from="shoot_start",
        ),
    )

    resolved_schedule = _resolve_in_lisbon(shoot_schedule=shoot_schedule)

    assert resolved_schedule.window_start_local == time(hour=18, minute=3)
    assert resolved_schedule.window_end_local == time(hour=20, minute=3)


def test_a_shoot_length_after_a_single_moment_counts_from_the_shoot_start() -> None:
    """Sunset has no end, so "start at sunset, shoot for an hour" is 19:08 to 20:08."""
    shoot_schedule = ShootSchedule(
        shoot_date=RESOLVED_TOMORROW,
        sun_window=SunWindow(
            sun_event="sunset",
            start_offset_minutes=0,
            end_offset_minutes=60,
            end_offset_from="shoot_start",
        ),
    )

    resolved_schedule = _resolve_in_lisbon(shoot_schedule=shoot_schedule)

    assert resolved_schedule.window_start_local == time(hour=19, minute=8)
    assert resolved_schedule.window_end_local == time(hour=20, minute=8)


def test_an_end_offset_must_be_in_range_for_the_point_it_counts_from() -> None:
    """Six hours after the event is a mistake, but a six hour shoot length is not."""
    with pytest.raises(ValidationError):
        SunWindow(
            sun_event="evening_golden_hour",
            start_offset_minutes=-30,
            end_offset_minutes=360,
            end_offset_from="event_end",
        )
    with pytest.raises(ValidationError):
        SunWindow(
            sun_event="evening_golden_hour",
            start_offset_minutes=-30,
            end_offset_minutes=0,
            end_offset_from="shoot_start",
        )
    six_hour_shoot = SunWindow(
        sun_event="evening_golden_hour",
        start_offset_minutes=-30,
        end_offset_minutes=360,
        end_offset_from="shoot_start",
    )
    assert six_hour_shoot.end_offset_minutes == 360


def test_a_window_with_no_morning_or_evening_is_kept_and_not_worked_out() -> None:
    """"Golden hour" alone has no time, and it must not be cleared like a missing sun event.

    The user is asked "morning or evening?" next. Clearing the window here
    would throw away the offsets they already gave.
    """
    shoot_schedule = ShootSchedule(
        shoot_date=RESOLVED_TOMORROW,
        sun_window=SunWindow(
            sun_event="golden_hour",
            start_offset_minutes=-30,
            end_offset_minutes=120,
            end_offset_from="shoot_start",
        ),
    )

    resolved_schedule = _resolve_in_lisbon(shoot_schedule=shoot_schedule)

    assert resolved_schedule == shoot_schedule


def test_a_schedule_without_a_day_keeps_its_sun_window_and_no_clock_times() -> None:
    """The sun event has no time until the day is known, so nothing is worked out yet."""
    shoot_schedule = ShootSchedule(sun_window=GOLDEN_HOUR_WITH_HALF_AN_HOUR_EACH_SIDE)

    resolved_schedule = _resolve_in_lisbon(shoot_schedule=shoot_schedule)

    assert resolved_schedule == shoot_schedule


def test_a_sun_event_that_does_not_happen_that_day_clears_the_window() -> None:
    """Svalbard has no golden hour at midsummer, so the user is asked for clock times instead."""
    shoot_schedule = ShootSchedule(
        shoot_date=date(year=2026, month=6, day=21),
        window_start_local=time(hour=20),
        window_end_local=time(hour=21),
        sun_window=GOLDEN_HOUR_WITH_HALF_AN_HOUR_EACH_SIDE,
    )

    resolved_sun_window = resolve_sun_window(
        shoot_schedule=shoot_schedule,
        latitude=78.22,
        longitude=15.65,
        timezone_name="Arctic/Longyearbyen",
    )
    resolved_schedule = resolved_sun_window.shoot_schedule

    assert resolved_sun_window.unavailable_reason is not None
    assert "evening golden hour" in resolved_sun_window.unavailable_reason
    assert resolved_schedule.sun_window is None
    assert resolved_schedule.window_start_local is None
    assert resolved_schedule.window_end_local is None
    assert resolved_schedule.missing_groups(place_is_resolved=True) == ["subject", "time"]


def test_an_end_at_a_clock_time_is_kept_and_only_the_start_follows_the_sun() -> None:
    """"30 min before morning golden hour, finished by 09:00" keeps 09:00 as the end.

    The end is the user's own `window_end_local`, so resolving the window
    writes only the start, and the sun window stays for a later change of day.
    """
    clock_end_window = SunWindow(
        sun_event="morning_golden_hour",
        start_offset_minutes=-30,
        end_offset_minutes=0,
        end_offset_from="clock_time",
    )
    shoot_schedule = ShootSchedule(
        shoot_date=RESOLVED_TOMORROW,
        window_end_local=time(hour=9),
        sun_window=clock_end_window,
    )

    resolved_schedule = _resolve_in_lisbon(shoot_schedule=shoot_schedule)

    assert resolved_schedule.window_start_local is not None
    assert resolved_schedule.window_start_local < time(hour=9)
    assert resolved_schedule.window_end_local == time(hour=9)
    assert resolved_schedule.sun_window == clock_end_window


def test_a_clock_time_end_must_have_a_zero_offset() -> None:
    """A non-zero offset would be ignored, so it is rejected instead of misleading."""
    with pytest.raises(ValidationError):
        SunWindow(
            sun_event="morning_golden_hour",
            start_offset_minutes=-30,
            end_offset_minutes=30,
            end_offset_from="clock_time",
        )


REYKJAVIK_LATITUDE = 64.1466
REYKJAVIK_LONGITUDE = -21.9426

HALF_AN_HOUR_BEFORE_SUNSET_UNTIL_AN_HOUR_AFTER = SunWindow(
    sun_event="sunset",
    start_offset_minutes=-30,
    end_offset_minutes=60,
    end_offset_from="event_end",
)


def _resolve_in_reykjavik(*, shoot_date: date) -> ShootSchedule:
    """Work the sunset window out in Reykjavik, where midsummer sunsets are after midnight."""
    return resolve_sun_window(
        shoot_schedule=ShootSchedule(
            shoot_date=shoot_date,
            sun_window=HALF_AN_HOUR_BEFORE_SUNSET_UNTIL_AN_HOUR_AFTER,
        ),
        latitude=REYKJAVIK_LATITUDE,
        longitude=REYKJAVIK_LONGITUDE,
        timezone_name="Atlantic/Reykjavik",
    ).shoot_schedule


def test_an_evening_sunset_after_midnight_belongs_to_the_shoot_evening() -> None:
    """On 2027-06-17 the sun sets at 00:00 on the 18th, so the evening of the 17th has a sunset.

    Astral gives that sunset to 18 June, so a search of 17 June alone says
    "no sunset" and clears the window. The window is 23:30 to 01:00.
    """
    resolved_schedule = _resolve_in_reykjavik(shoot_date=date(year=2027, month=6, day=17))

    assert resolved_schedule.sun_window == HALF_AN_HOUR_BEFORE_SUNSET_UNTIL_AN_HOUR_AFTER
    assert resolved_schedule.window_start_local == time(hour=23, minute=30)
    assert resolved_schedule.window_end_local == time(hour=1, minute=0)
    assert resolved_schedule.window_starts_next_day is False


def test_an_evening_sunset_uses_the_one_after_noon_not_the_one_in_the_small_hours() -> None:
    """On 2027-06-18 the evening sunset is 00:01 on the 19th, not the 00:00 sunset earlier that day."""
    resolved_schedule = _resolve_in_reykjavik(shoot_date=date(year=2027, month=6, day=18))

    assert resolved_schedule.window_start_local == time(hour=23, minute=31)
    assert resolved_schedule.window_end_local == time(hour=1, minute=1)


def test_a_window_that_starts_at_a_sunset_after_midnight_starts_the_next_day() -> None:
    """On 2027-06-21 the sun sets after midnight, so a window starting at sunset starts on the 22nd.

    The clock times carry no date. Without `window_starts_next_day`, every
    reader would put the 00:0x start on the morning of the 21st, a day early.
    """
    from_sunset_for_an_hour = SunWindow(
        sun_event="sunset",
        start_offset_minutes=0,
        end_offset_minutes=60,
        end_offset_from="shoot_start",
    )

    resolved_schedule = resolve_sun_window(
        shoot_schedule=ShootSchedule(
            shoot_date=date(year=2027, month=6, day=21),
            sun_window=from_sunset_for_an_hour,
        ),
        latitude=REYKJAVIK_LATITUDE,
        longitude=REYKJAVIK_LONGITUDE,
        timezone_name="Atlantic/Reykjavik",
    ).shoot_schedule

    assert resolved_schedule.window_start_local is not None
    assert resolved_schedule.window_start_local.hour == 0
    assert resolved_schedule.window_end_local is not None
    assert resolved_schedule.window_end_local.hour == 1
    assert resolved_schedule.window_starts_next_day is True
