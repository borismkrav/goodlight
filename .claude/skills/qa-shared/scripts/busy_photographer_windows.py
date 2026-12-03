"""Chooses when on a shoot day each seeded shoot happens.

Golden hour, sunset and night windows come from the project's own sun
calculation (`look_up_sun_events_for_dates`, the function the app's sun chart uses),
so the seeded times agree with what the Light and Weather tab shows for that city
and date. Other windows are plain clock times. This module needs the project root
on `PYTHONPATH` for that import.
"""

import random
from datetime import date
from zoneinfo import ZoneInfo

from astral import Observer

from backend.bin.sun_events import look_up_sun_events_for_dates
from busy_photographer_records import PlaceChoice, ShootWindow
from busy_photographer_vocabulary import ShootTheme

# How likely each kind of window is for a theme without its own entry below.
DEFAULT_WINDOW_WEIGHTS = {"morning": 3, "afternoon": 3, "golden_hour": 2, "sunset": 1, "night": 0, "full_day": 1, "quick": 1}
WINDOW_WEIGHTS_BY_SUBJECT = {
    "cityscape": {"morning": 0, "afternoon": 0, "golden_hour": 3, "sunset": 4, "night": 4, "full_day": 0, "quick": 1},
    "street": {"morning": 5, "afternoon": 4, "golden_hour": 1, "sunset": 1, "night": 0, "full_day": 0, "quick": 2},
    "fashion": {"morning": 2, "afternoon": 2, "golden_hour": 1, "sunset": 0, "night": 0, "full_day": 5, "quick": 0},
    "product": {"morning": 2, "afternoon": 2, "golden_hour": 0, "sunset": 0, "night": 0, "full_day": 5, "quick": 1},
    "portrait": {"morning": 3, "afternoon": 4, "golden_hour": 1, "sunset": 0, "night": 0, "full_day": 2, "quick": 3},
    "engagement": {"morning": 1, "afternoon": 2, "golden_hour": 5, "sunset": 3, "night": 0, "full_day": 0, "quick": 0},
}
LAST_MINUTE_OF_DAY = 24 * 60 - 5


def round_to_five_minutes(*, minute_of_day: float) -> int:
    """Round a minute-of-day value to the nearest multiple of 5.

    Setups and activities on the Shoot Day chart snap to 5 minutes, so windows
    that come from sun times are rounded the same way.

    Args:
        minute_of_day: Minutes after local midnight.
    """
    return int(round(minute_of_day / 5) * 5)


def choose_shoot_window(*, rng: random.Random, window_kind: str, theme: ShootTheme, shoot_date: date, place: PlaceChoice) -> ShootWindow:
    """Choose when on the shoot day the shoot happens.

    A day with two shoots needs windows that fit around, or deliberately overlap,
    each other, so those kinds are fixed. Every other day draws a kind of window
    from the weights for the theme.

    Args:
        rng: The seeded random generator.
        window_kind: any, morning_only, evening_only or overlap_morning.
        theme: The kind of shoot, which sets what times are likely.
        shoot_date: The day of the shoot.
        place: The city, for sun times.

    Returns:
        The window.
    """
    if window_kind == "morning_only":
        return ShootWindow(start_minute=7 * 60 + 30, end_minute=11 * 60 + 30, time_of_day="morning")
    if window_kind == "overlap_morning":
        return ShootWindow(start_minute=10 * 60, end_minute=13 * 60, time_of_day="morning")
    if window_kind == "evening_only":
        return build_sun_window(rng=rng, time_of_day="golden_hour", shoot_date=shoot_date, place=place)

    window_weights = WINDOW_WEIGHTS_BY_SUBJECT.get(theme.subject, DEFAULT_WINDOW_WEIGHTS)
    time_of_day = rng.choices(population=list(window_weights), weights=list(window_weights.values()), k=1)[0]
    if time_of_day in ("golden_hour", "sunset", "night"):
        return build_sun_window(rng=rng, time_of_day=time_of_day, shoot_date=shoot_date, place=place)
    return build_clock_window(rng=rng, time_of_day=time_of_day)


def build_clock_window(*, rng: random.Random, time_of_day: str) -> ShootWindow:
    """Build a window that does not depend on the sun: morning, afternoon, full day or quick.

    The app only accepts morning, afternoon, golden_hour, sunset and night as the
    stored label, so a full day is labelled by when it starts (morning) and a
    quick shoot by its start time.

    Args:
        rng: The seeded random generator.
        time_of_day: morning, afternoon, full_day or quick.
    """
    if time_of_day == "morning":
        start_minute = rng.choice(seq=range(6 * 60 + 30, 9 * 60 + 31, 30))
        duration_minutes = rng.choice(seq=range(90, 241, 30))
        return ShootWindow(start_minute=start_minute, end_minute=start_minute + duration_minutes, time_of_day="morning")
    if time_of_day == "afternoon":
        start_minute = rng.choice(seq=range(12 * 60, 15 * 60 + 31, 30))
        duration_minutes = rng.choice(seq=range(90, 211, 30))
        return ShootWindow(start_minute=start_minute, end_minute=start_minute + duration_minutes, time_of_day="afternoon")
    if time_of_day == "full_day":
        start_minute = rng.choice(seq=range(8 * 60, 10 * 60 + 1, 30))
        duration_minutes = rng.choice(seq=range(480, 661, 30))
        return ShootWindow(start_minute=start_minute, end_minute=start_minute + duration_minutes, time_of_day="morning")
    start_minute = rng.choice(seq=range(7 * 60, 17 * 60 + 1, 30))
    duration_minutes = rng.choice(seq=(30, 45, 60))
    label = "morning" if start_minute < 12 * 60 else "afternoon"
    return ShootWindow(start_minute=start_minute, end_minute=start_minute + duration_minutes, time_of_day=label)


def build_sun_window(*, rng: random.Random, time_of_day: str, shoot_date: date, place: PlaceChoice) -> ShootWindow:
    """Build a golden hour, sunset or night window from the real sun times for the city and date.

    If the sun calculation has no such event for that date, the window falls
    back to a fixed evening time so the seed never stops on a missing event.

    Args:
        rng: The seeded random generator.
        time_of_day: golden_hour, sunset or night.
        shoot_date: The day of the shoot.
        place: The city, for latitude, longitude and timezone.
    """
    observer = Observer(latitude=place.latitude, longitude=place.longitude)
    sun_events = look_up_sun_events_for_dates(
        observer=observer, timezone=ZoneInfo(place.timezone_name), event_dates=[shoot_date]
    ).events
    sun_event_by_kind = {sun_event.kind: sun_event for sun_event in sun_events}
    evening_golden_hour = sun_event_by_kind.get("evening_golden_hour")
    sunset = sun_event_by_kind.get("sunset")
    if evening_golden_hour is None or evening_golden_hour.end is None or sunset is None:
        return ShootWindow(start_minute=17 * 60 + 30, end_minute=19 * 60, time_of_day=time_of_day)

    golden_hour_start_minute = evening_golden_hour.start.hour * 60 + evening_golden_hour.start.minute
    golden_hour_end_minute = evening_golden_hour.end.hour * 60 + evening_golden_hour.end.minute
    sunset_minute = sunset.start.hour * 60 + sunset.start.minute
    if time_of_day == "golden_hour":
        start_minute = golden_hour_start_minute - rng.choice(seq=(0, 10, 15, 30))
        end_minute = golden_hour_end_minute + rng.choice(seq=(10, 15, 20, 30))
    elif time_of_day == "sunset":
        start_minute = sunset_minute - rng.choice(seq=(45, 60, 75))
        end_minute = sunset_minute + rng.choice(seq=(15, 20, 30))
    else:
        start_minute = sunset_minute + rng.choice(seq=(30, 45, 60))
        end_minute = start_minute + rng.choice(seq=(90, 120, 150))
    return ShootWindow(
        start_minute=round_to_five_minutes(minute_of_day=start_minute),
        end_minute=round_to_five_minutes(minute_of_day=min(end_minute, LAST_MINUTE_OF_DAY)),
        time_of_day=time_of_day,
    )
