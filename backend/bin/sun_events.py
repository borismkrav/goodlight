"""Astral's sun events for one or more dates, read by the sun chart, the schedule, and the session.

These functions remember nothing between calls, so they stay at module level.
`SunChartService` calls `look_up_sun_events_for_dates` for the chart and the Day
tab, and searches the next date too when the shoot runs past midnight.
`resolve_sun_window` in `backend/plan/sun_window.py` calls it to turn a window
such as "30 minutes before golden hour" into clock times, and
`ToolRegistryService` calls it so the `get_shoot_schedule` tool can tell Claude
the day's golden hour. One function serves all three, so the schedule, the
session, and the chart on screen agree. It also returns the reason an event does
not happen (the midnight sun, the polar night), so no reader has to guess why a
list is empty. Keeping the Astral calls apart from the chart also lets a test
check the sun times without building a chart.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from astral import Observer, SunDirection
from astral.sun import (
    azimuth,
    blue_hour,
    elevation,
    golden_hour,
    midnight,
    noon,
    sunrise,
    sunset,
)

from backend.schemas.sun_models import (
    MissingSunEvent,
    SunEvent,
    SunEventKind,
    SunEventLookup,
)

# Astral's sunrise and sunset happen when the sun's centre is this far below
# the geometric horizon, which allows for the sun's size and the bending of its
# light in the air.
HORIZON_EVENT_SUN_HEIGHT_DEGREES = -0.833

# The sun heights Astral uses for golden hour (-4 to +6 degrees) and blue hour
# (-6 to -4 degrees). An event happens only when the sun passes through both
# heights of its band during the date.
GOLDEN_HOUR_LOWER_SUN_HEIGHT_DEGREES = -4.0
GOLDEN_HOUR_UPPER_SUN_HEIGHT_DEGREES = 6.0
BLUE_HOUR_LOWER_SUN_HEIGHT_DEGREES = -6.0
BLUE_HOUR_UPPER_SUN_HEIGHT_DEGREES = -4.0


@dataclass(frozen=True)
class _SunEventFinder:
    """How to look up one kind of sun event, and the sun heights it needs.

    Attributes:
        kind: Which event this finds.
        label: A short name a screen or the model can read.
        find_times: Asks Astral for the event's start and end. Astral raises
            `ValueError` when the event does not happen.
        lowest_sun_height_needed_degrees: The sun must go down to this height
            during the date, or the event does not happen.
        highest_sun_height_needed_degrees: The sun must climb to this height
            during the date, or the event does not happen.
    """

    kind: SunEventKind
    label: str
    find_times: Callable[[], tuple[datetime, datetime | None]]
    lowest_sun_height_needed_degrees: float
    highest_sun_height_needed_degrees: float

    @property
    def is_horizon_event(self) -> bool:
        """Say whether this is sunrise or sunset, which the sun's height at the horizon decides."""
        return self.lowest_sun_height_needed_degrees == HORIZON_EVENT_SUN_HEIGHT_DEGREES


def look_up_sun_events_for_dates(
    *, observer: Observer, timezone: ZoneInfo, event_dates: list[date]
) -> SunEventLookup:
    """Find the sun events of several dates and explain each one that never happens.

    A shoot that runs past midnight needs the next date as well: Astral gives
    each event to the date it falls on, so the sunset at 00:02 on 22 June
    belongs to 22 June. An event counts as missing only when none of the dates
    has it, and its reason comes from the first date.

    Args:
        observer: The place the sun is seen from.
        timezone: The place's timezone, so the times are local.
        event_dates: The calendar dates, in that timezone, to search.

    Returns:
        The events of every date, earliest first, and the missing ones.
    """
    found_events: list[SunEvent] = []
    missing_event_by_kind: dict[SunEventKind, MissingSunEvent] = {}
    for event_date in event_dates:
        one_date_lookup = _look_up_sun_events_for_one_date(
            observer=observer, timezone=timezone, event_date=event_date
        )
        found_events.extend(one_date_lookup.events)
        for missing_event in one_date_lookup.missing_events:
            missing_event_by_kind.setdefault(missing_event.kind, missing_event)
    found_event_kinds = {found_event.kind for found_event in found_events}
    missing_events = [
        missing_event
        for missing_kind, missing_event in missing_event_by_kind.items()
        if missing_kind not in found_event_kinds
    ]
    found_events.sort(key=lambda found_event: found_event.start)
    return SunEventLookup(events=found_events, missing_events=missing_events)


def _look_up_sun_events_for_one_date(
    *, observer: Observer, timezone: ZoneInfo, event_date: date
) -> SunEventLookup:
    """Ask Astral for each of the six events on one date and explain the ones it cannot give.

    Args:
        observer: The place the sun is seen from.
        timezone: The place's timezone, so the times are local.
        event_date: The calendar date, in that timezone.

    Returns:
        The events that happen on that date, earliest first, and each event
        that does not, with its reason.
    """
    sun_events: list[SunEvent] = []
    missing_events: list[MissingSunEvent] = []
    for event_finder in _build_event_finders(
        observer=observer, timezone=timezone, event_date=event_date
    ):
        try:
            event_start, event_end = event_finder.find_times()
        except ValueError:
            missing_events.append(
                MissingSunEvent(
                    kind=event_finder.kind,
                    label=event_finder.label,
                    reason=_explain_why_event_does_not_happen(
                        event_finder=event_finder,
                        observer=observer,
                        timezone=timezone,
                        event_date=event_date,
                    ),
                )
            )
            continue
        sun_events.append(
            SunEvent(
                kind=event_finder.kind,
                label=event_finder.label,
                start=event_start,
                end=event_end,
            )
        )
    sun_events.sort(key=lambda sun_event: sun_event.start)
    return SunEventLookup(events=sun_events, missing_events=missing_events)


def _build_event_finders(
    *, observer: Observer, timezone: ZoneInfo, event_date: date
) -> list[_SunEventFinder]:
    """Describe how to look up each of the six events on one date.

    Args:
        observer: The place the sun is seen from.
        timezone: The place's timezone, so the times are local.
        event_date: The calendar date, in that timezone.

    Returns:
        One finder per event kind.
    """
    return [
        _SunEventFinder(
            kind="sunrise",
            label="Sunrise",
            find_times=lambda: (
                sunrise(observer=observer, date=event_date, tzinfo=timezone),
                None,
            ),
            lowest_sun_height_needed_degrees=HORIZON_EVENT_SUN_HEIGHT_DEGREES,
            highest_sun_height_needed_degrees=HORIZON_EVENT_SUN_HEIGHT_DEGREES,
        ),
        _SunEventFinder(
            kind="morning_golden_hour",
            label="Morning golden hour",
            find_times=lambda: golden_hour(
                observer=observer,
                date=event_date,
                direction=SunDirection.RISING,
                tzinfo=timezone,
            ),
            lowest_sun_height_needed_degrees=GOLDEN_HOUR_LOWER_SUN_HEIGHT_DEGREES,
            highest_sun_height_needed_degrees=GOLDEN_HOUR_UPPER_SUN_HEIGHT_DEGREES,
        ),
        _SunEventFinder(
            kind="morning_blue_hour",
            label="Morning blue hour",
            find_times=lambda: blue_hour(
                observer=observer,
                date=event_date,
                direction=SunDirection.RISING,
                tzinfo=timezone,
            ),
            lowest_sun_height_needed_degrees=BLUE_HOUR_LOWER_SUN_HEIGHT_DEGREES,
            highest_sun_height_needed_degrees=BLUE_HOUR_UPPER_SUN_HEIGHT_DEGREES,
        ),
        _SunEventFinder(
            kind="evening_golden_hour",
            label="Evening golden hour",
            find_times=lambda: golden_hour(
                observer=observer,
                date=event_date,
                direction=SunDirection.SETTING,
                tzinfo=timezone,
            ),
            lowest_sun_height_needed_degrees=GOLDEN_HOUR_LOWER_SUN_HEIGHT_DEGREES,
            highest_sun_height_needed_degrees=GOLDEN_HOUR_UPPER_SUN_HEIGHT_DEGREES,
        ),
        _SunEventFinder(
            kind="sunset",
            label="Sunset",
            find_times=lambda: (
                sunset(observer=observer, date=event_date, tzinfo=timezone),
                None,
            ),
            lowest_sun_height_needed_degrees=HORIZON_EVENT_SUN_HEIGHT_DEGREES,
            highest_sun_height_needed_degrees=HORIZON_EVENT_SUN_HEIGHT_DEGREES,
        ),
        _SunEventFinder(
            kind="evening_blue_hour",
            label="Evening blue hour",
            find_times=lambda: blue_hour(
                observer=observer,
                date=event_date,
                direction=SunDirection.SETTING,
                tzinfo=timezone,
            ),
            lowest_sun_height_needed_degrees=BLUE_HOUR_LOWER_SUN_HEIGHT_DEGREES,
            highest_sun_height_needed_degrees=BLUE_HOUR_UPPER_SUN_HEIGHT_DEGREES,
        ),
    ]


def _explain_why_event_does_not_happen(
    *,
    event_finder: _SunEventFinder,
    observer: Observer,
    timezone: ZoneInfo,
    event_date: date,
) -> str:
    """Write the one sentence that says why Astral has no time for this event on this date.

    Every event needs the sun to pass through a band of heights, so this
    compares the sun's highest height of the date (at solar noon) and its
    lowest (at solar midnight) with the heights the event needs. Sunrise and
    sunset are named as the polar night and the midnight sun, because those are
    the words a photographer knows. Without this sentence the screen shows an
    empty list and the assistant has to guess the cause.

    Args:
        event_finder: The event that Astral could not find.
        observer: The place the sun is seen from.
        timezone: The place's timezone.
        event_date: The calendar date the event was searched on.

    Returns:
        A sentence such as "There is no sunset on this date: the sun stays
        above the horizon all day (midnight sun)."
    """
    highest_sun_height_degrees = elevation(
        observer=observer,
        dateandtime=noon(observer=observer, date=event_date, tzinfo=timezone),
    )
    lowest_sun_height_degrees = elevation(
        observer=observer,
        dateandtime=midnight(observer=observer, date=event_date, tzinfo=timezone),
    )
    event_name = event_finder.label.lower()
    sun_never_climbs_high_enough = (
        highest_sun_height_degrees < event_finder.highest_sun_height_needed_degrees
    )
    sun_never_drops_low_enough = (
        lowest_sun_height_degrees > event_finder.lowest_sun_height_needed_degrees
    )
    if sun_never_climbs_high_enough and event_finder.is_horizon_event:
        cause = "the sun stays below the horizon all day (polar night)"
    elif sun_never_climbs_high_enough:
        cause = (
            f"the sun only climbs to {round(highest_sun_height_degrees)}° and "
            f"{event_name} needs it to reach "
            f"{round(event_finder.highest_sun_height_needed_degrees)}°"
        )
    elif sun_never_drops_low_enough and event_finder.is_horizon_event:
        cause = "the sun stays above the horizon all day (midnight sun)"
    elif sun_never_drops_low_enough:
        cause = (
            f"the sun only drops to {round(lowest_sun_height_degrees)}° and "
            f"{event_name} needs it to go down to "
            f"{round(event_finder.lowest_sun_height_needed_degrees)}°"
        )
    else:
        cause = "the sun does not pass through the heights it needs here"
    return f"There is no {event_name} on this date: {cause}."


def sun_azimuth_degrees_at(*, observer: Observer, moment: datetime) -> float:
    """Return the sun's compass bearing at one moment, rounded to one decimal.

    Args:
        observer: The place the sun is seen from.
        moment: A timezone-aware moment.

    Returns:
        Degrees clockwise from north, so 90 is east and 270 is west.
    """
    return round(azimuth(observer=observer, dateandtime=moment), 1)
