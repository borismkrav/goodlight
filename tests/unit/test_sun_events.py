"""Checks the Astral events the sun chart and the sun tool share.

The tests use fixed Miami coordinates and a fixed date, so the expected order
of the day's events is stable.
"""

from datetime import date
from zoneinfo import ZoneInfo

from astral import Observer

from backend.bin.sun_events import (
    look_up_sun_events_for_dates,
    sun_azimuth_degrees_at,
)

MIAMI_OBSERVER = Observer(latitude=25.786, longitude=-80.186)
LOCAL_ZONE = ZoneInfo("America/New_York")
SHOOT_DATE = date(year=2026, month=10, day=20)

REYKJAVIK_OBSERVER = Observer(latitude=64.1466, longitude=-21.9426)
REYKJAVIK_ZONE = ZoneInfo("Atlantic/Reykjavik")
TROMSO_OBSERVER = Observer(latitude=69.6492, longitude=18.9553)
TROMSO_ZONE = ZoneInfo("Europe/Oslo")


def test_a_whole_day_has_all_six_events_in_time_order() -> None:
    """Miami in October has every event, and the list is sorted by start."""
    sun_events = look_up_sun_events_for_dates(
        observer=MIAMI_OBSERVER, timezone=LOCAL_ZONE, event_dates=[SHOOT_DATE]
    ).events

    assert {sun_event.kind for sun_event in sun_events} == {
        "sunrise",
        "sunset",
        "morning_golden_hour",
        "evening_golden_hour",
        "morning_blue_hour",
        "evening_blue_hour",
    }
    assert [sun_event.start for sun_event in sun_events] == sorted(
        sun_event.start for sun_event in sun_events
    )


def test_sunset_azimuth_is_in_the_west() -> None:
    """The sun sets in the western half of the compass in Miami in October."""
    sun_events = look_up_sun_events_for_dates(
        observer=MIAMI_OBSERVER, timezone=LOCAL_ZONE, event_dates=[SHOOT_DATE]
    ).events
    sunset_event = next(event for event in sun_events if event.kind == "sunset")

    azimuth_degrees = sun_azimuth_degrees_at(
        observer=MIAMI_OBSERVER, moment=sunset_event.start
    )

    assert 240 < azimuth_degrees < 280


def test_the_next_dates_sunset_is_found_when_the_window_runs_past_midnight() -> None:
    """Reykjavik's sunset on 21 June 2027 falls at 00:02 on the 22nd, so the 22nd must be searched.

    A 22:00 to 01:00 window contains that sunset. Astral gives it to the 22nd, so
    searching only the 21st leaves it out.
    """
    sun_event_lookup = look_up_sun_events_for_dates(
        observer=REYKJAVIK_OBSERVER,
        timezone=REYKJAVIK_ZONE,
        event_dates=[date(year=2027, month=6, day=21), date(year=2027, month=6, day=22)],
    )

    sunsets_on_the_next_date = [
        sun_event
        for sun_event in sun_event_lookup.events
        if sun_event.kind == "sunset" and sun_event.start.date() == date(year=2027, month=6, day=22)
    ]
    assert len(sunsets_on_the_next_date) == 1
    assert sunsets_on_the_next_date[0].start.strftime("%H:%M") == "00:02"


def test_a_polar_summer_date_says_golden_hour_is_missing_because_the_sun_stays_high() -> None:
    """Reykjavik at midsummer never drops to -4 degrees, so there is no golden or blue hour."""
    sun_event_lookup = look_up_sun_events_for_dates(
        observer=REYKJAVIK_OBSERVER,
        timezone=REYKJAVIK_ZONE,
        event_dates=[date(year=2027, month=6, day=21)],
    )

    reason_by_kind = {
        missing_event.kind: missing_event.reason
        for missing_event in sun_event_lookup.missing_events
    }
    assert set(reason_by_kind) == {
        "morning_golden_hour",
        "evening_golden_hour",
        "morning_blue_hour",
        "evening_blue_hour",
    }
    assert reason_by_kind["evening_golden_hour"] == (
        "There is no evening golden hour on this date: the sun only drops to -2° "
        "and evening golden hour needs it to go down to -4°."
    )


def test_the_polar_night_says_there_is_no_sunrise_or_sunset() -> None:
    """Tromsø on 21 December 2026 keeps the sun below the horizon all day."""
    sun_event_lookup = look_up_sun_events_for_dates(
        observer=TROMSO_OBSERVER,
        timezone=TROMSO_ZONE,
        event_dates=[date(year=2026, month=12, day=21)],
    )

    reason_by_kind = {
        missing_event.kind: missing_event.reason
        for missing_event in sun_event_lookup.missing_events
    }
    assert reason_by_kind["sunrise"] == (
        "There is no sunrise on this date: the sun stays below the horizon all day (polar night)."
    )
    assert reason_by_kind["sunset"] == (
        "There is no sunset on this date: the sun stays below the horizon all day (polar night)."
    )
    assert "only climbs to -3°" in reason_by_kind["morning_golden_hour"]
    assert {sun_event.kind for sun_event in sun_event_lookup.events} == {
        "morning_blue_hour",
        "evening_blue_hour",
    }


def test_an_event_found_on_one_searched_date_is_not_reported_missing() -> None:
    """A sunrise that exists on either date is an event, so it has no missing entry."""
    sun_event_lookup = look_up_sun_events_for_dates(
        observer=MIAMI_OBSERVER,
        timezone=LOCAL_ZONE,
        event_dates=[SHOOT_DATE, date(year=2026, month=10, day=21)],
    )

    assert sun_event_lookup.missing_events == []
    assert len(sun_event_lookup.events) == 12
