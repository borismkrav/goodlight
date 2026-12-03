"""Turn a shoot window tied to a sun event into clock times in the shoot city.

`ShootSchedule.sun_window` holds a window such as "30 minutes before evening
golden hour until 30 minutes after it", or "30 minutes before evening golden
hour, for 2 hours". `resolve_sun_window` is the step after
the place and the day are resolved: it asks Astral, through
`look_up_sun_events_for_dates`, when that event happens on the shoot day at the
shoot city, and writes `window_start_local` and `window_end_local` from it.
A morning event is the one on the shoot date. An evening event is the first one
after noon of the shoot date, which near the poles in midsummer can be a sunset
at 00:02 on the next calendar date.
A window that ends at a clock time ("finish by 9 a.m.") writes only the start.
A bare sunrise or sunset window follows the light around the moment, not the
instant the sun crosses the horizon (`_find_followed_sun_period`).
Python does the arithmetic instead of Claude, so the clock times come out the
same every time and match the sun chart, which reads the same function. It is
a plain function because it remembers nothing between calls.
"""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from astral import Observer
from pydantic import BaseModel

from backend.bin.sun_events import look_up_sun_events_for_dates
from backend.schemas.models import ShootSchedule
from backend.schemas.sun_models import SunEvent, SunEventKind

_EVENING_SUN_EVENT_KINDS: frozenset[SunEventKind] = frozenset(
    {"sunset", "evening_golden_hour", "evening_blue_hour"}
)

# The sun events that make up a bare "sunrise shoot" or "sunset shoot"
# (`SunWindow.covers_the_light_around_sunrise_or_sunset`). Astral's sunrise is
# the moment the sun's edge crosses the horizon, but a photographer who books a
# sunrise shoot means the light around it: morning blue hour, then the sunrise,
# then morning golden hour. Sunset is the same in reverse: evening golden hour,
# the sunset, then evening blue hour.
_SUN_PERIOD_PART_KINDS: dict[SunEventKind, tuple[SunEventKind, ...]] = {
    "sunrise": ("morning_blue_hour", "sunrise", "morning_golden_hour"),
    "sunset": ("evening_golden_hour", "sunset", "evening_blue_hour"),
}

# How far from the sunrise or the sunset a blue or golden hour may start and
# still belong to it. Near the poles in midsummer a blue hour can be missing
# on the shoot night and present on the next one, 24 hours later. Twelve hours
# keeps the next night's period out, and keeps in a golden hour that lasts
# several hours at a high latitude.
_SUN_PERIOD_PART_MAXIMUM_DISTANCE = timedelta(hours=12)


class ResolvedSunWindow(BaseModel):
    """A schedule after its sun window was worked out, with the reason when it could not be.

    `resolve_sun_window` clears the window when the sun event does not happen
    that day. The schedule alone then looks like a window the user never gave,
    so the reason travels with it and the assistant can say why.

    Attributes:
        shoot_schedule: The schedule with its clock times set from the sun, or
            with the window cleared when the event does not happen.
        unavailable_reason: One sentence that says why the sun event does not
            happen on the shoot date, or None when the window was worked out
            or did not need working out.
    """

    shoot_schedule: ShootSchedule
    unavailable_reason: str | None = None


class _FollowedSunEventSearch(BaseModel):
    """What the search for the sun event a window follows found.

    Attributes:
        sun_event: The event on the shoot day, or None when there is none.
        unavailable_reason: One sentence that says why there is none, or None
            when `sun_event` was found.
    """

    sun_event: SunEvent | None = None
    unavailable_reason: str | None = None


def resolve_sun_window(
    *,
    shoot_schedule: ShootSchedule,
    latitude: float,
    longitude: float,
    timezone_name: str,
) -> ResolvedSunWindow:
    """Return the schedule with its clock window worked out from its sun window.

    A schedule with no `sun_window`, or with no `shoot_date` yet, is returned
    as it is, because the sun event has no time until the day is known. An
    evening event is the one that belongs to the evening of the shoot date (see
    `_find_followed_sun_event`), so "sunset on 21 June" in Reykjavik is the
    00:02 sunset that starts the night of 21 June, not the one 24 hours
    earlier. The clock times carry no date, so when the shoot starts on the
    day after `shoot_date`, `window_starts_next_day` is set; without it every
    reader would put that 00:02 start on 21 June, a day early. The `sun_window` stays on the returned schedule, so a later change
    of day or city works the clock times out again. When the sun event does not
    happen on that day, such as golden hour near the poles in midsummer, the
    `sun_window` and both clock times are cleared. The time group is then
    missing again, and the user is asked for clock times instead of being
    given a window that does not exist. The returned `unavailable_reason` says
    why, such as the midnight sun, so the question can explain it. A window
    whose event is only `golden_hour` or `blue_hour` is returned as it is:
    Astral has no event of that name, so searching for it would find nothing
    and clear the window the user is about to complete by saying "evening".

    A bare sunrise or sunset window, with no offsets and no length of its own,
    follows the whole period a person means by that word, from the start of
    blue hour to the end of golden hour (`_find_followed_sun_period`). Any other
    window on sunrise or sunset counts from the moment.

    The shoot start is the sun event's start plus `start_offset_minutes`. The
    shoot end is `end_offset_minutes` after the point `end_offset_from` names:
    the sun event's end, or the shoot start. Counting from the shoot start
    means "shoot for 2 hours" needs no knowledge of how long the event lasts
    that day. When `end_offset_from` is `clock_time`, the end is the user's
    own `window_end_local` ("finish by 9 a.m."), so it is left as it is and
    only the start is worked out.

    Args:
        shoot_schedule: The schedule after its place and day were resolved.
        latitude: Latitude the sun is seen from.
        longitude: Longitude the sun is seen from.
        timezone_name: IANA timezone of the shoot city, so the clock times are
            local, like every other `window_start_local`.

    A window whose end comes out at or before its start, such as one that
    starts an hour after a short golden hour begins and ends an hour before it
    ends, is cleared with a reason like an event that does not happen. Every
    screen reads an end at or before the start as the next day, so storing it
    would show a window of up to 24 hours that the person never asked for.

    Returns:
        The schedule with `window_start_local`, `window_end_local`, and
        `window_starts_next_day` set from the sun event, cut to the whole
        minute, and the reason when the event does not happen that day or the
        window would end before it starts.
    """
    sun_window = shoot_schedule.sun_window
    if sun_window is None or shoot_schedule.shoot_date is None:
        return ResolvedSunWindow(shoot_schedule=shoot_schedule)
    if sun_window.leaves_morning_or_evening_open:
        return ResolvedSunWindow(shoot_schedule=shoot_schedule)
    followed_sun_event_search = _find_followed_sun_period(
        sun_event_kind=sun_window.sun_event,
        covers_the_light_around_the_moment=sun_window.covers_the_light_around_sunrise_or_sunset,
        observer=Observer(latitude=latitude, longitude=longitude),
        timezone=ZoneInfo(timezone_name),
        shoot_date=shoot_schedule.shoot_date,
    )
    followed_sun_event = followed_sun_event_search.sun_event
    if followed_sun_event is None:
        return _cleared_sun_window(
            shoot_schedule=shoot_schedule,
            unavailable_reason=followed_sun_event_search.unavailable_reason,
        )
    sun_event_end = followed_sun_event.end
    if sun_event_end is None:
        sun_event_end = followed_sun_event.start
    shoot_start = followed_sun_event.start + timedelta(
        minutes=sun_window.start_offset_minutes
    )
    window_start_local = _local_clock_time_to_the_minute(moment=shoot_start)
    window_starts_next_day = shoot_start.date() > shoot_schedule.shoot_date
    if sun_window.ends_at_clock_time:
        return ResolvedSunWindow(
            shoot_schedule=shoot_schedule.model_copy(
                update={
                    "window_start_local": window_start_local,
                    "window_starts_next_day": window_starts_next_day,
                }
            )
        )
    end_offset_reference = sun_event_end
    if sun_window.end_offset_from == "shoot_start":
        end_offset_reference = shoot_start
    shoot_end = end_offset_reference + timedelta(minutes=sun_window.end_offset_minutes)
    if shoot_end <= shoot_start:
        return _cleared_sun_window(
            shoot_schedule=shoot_schedule,
            unavailable_reason=(
                "With those offsets the window would end before it starts on the shoot day."
            ),
        )
    return ResolvedSunWindow(
        shoot_schedule=shoot_schedule.model_copy(
            update={
                "window_start_local": window_start_local,
                "window_end_local": _local_clock_time_to_the_minute(moment=shoot_end),
                "window_starts_next_day": window_starts_next_day,
            }
        )
    )


def _cleared_sun_window(
    *, shoot_schedule: ShootSchedule, unavailable_reason: str | None
) -> ResolvedSunWindow:
    """Return the schedule with its sun window and clock times removed, and the reason.

    The time group is then missing again, so the person is asked for clock
    times, and the reason lets the question say why.

    Args:
        shoot_schedule: The schedule whose window cannot be worked out.
        unavailable_reason: One sentence that says why.

    Returns:
        The schedule without a window, and the reason.
    """
    return ResolvedSunWindow(
        shoot_schedule=shoot_schedule.model_copy(
            update={
                "sun_window": None,
                "window_start_local": None,
                "window_end_local": None,
                "window_starts_next_day": False,
            }
        ),
        unavailable_reason=unavailable_reason,
    )


def _find_followed_sun_period(
    *,
    sun_event_kind: str,
    covers_the_light_around_the_moment: bool,
    observer: Observer,
    timezone: ZoneInfo,
    shoot_date: date,
) -> _FollowedSunEventSearch:
    """Find the event a window follows, widening a bare sunrise or sunset to the light around it.

    When `covers_the_light_around_the_moment` is true, the result for
    `sunrise` runs from the start of morning blue hour to the end of morning
    golden hour, and for `sunset` from the start of evening golden hour to the
    end of evening blue hour (`_SUN_PERIOD_PART_KINDS`).
    The sunrise or sunset itself must happen that day: in the polar night
    there is no sunrise, and the reason says so. A blue or golden hour that
    does not happen that day, such as blue hour in a white night, is left out,
    and the period is made of the parts that do. A part counts only when it
    starts within `_SUN_PERIOD_PART_MAXIMUM_DISTANCE` of the sunrise or the
    sunset, so the next night's blue hour is never taken. Every other event is
    found as it is (`_find_followed_sun_event`).

    Args:
        sun_event_kind: The event the window follows.
        covers_the_light_around_the_moment: True for a bare sunrise or sunset
            window, which follows the light around the moment.
        observer: The place the sun is seen from.
        timezone: The place's timezone, so the times are local.
        shoot_date: The calendar date the person named.

    Returns:
        The event or period, or the reason there is none on that day.
    """
    anchor_search = _find_followed_sun_event(
        sun_event_kind=sun_event_kind,
        observer=observer,
        timezone=timezone,
        shoot_date=shoot_date,
    )
    anchor_event = anchor_search.sun_event
    if anchor_event is None or not covers_the_light_around_the_moment:
        return anchor_search
    period_part_kinds = _SUN_PERIOD_PART_KINDS[sun_event_kind]
    sun_event_lookup = look_up_sun_events_for_dates(
        observer=observer,
        timezone=timezone,
        event_dates=[
            anchor_event.start.date() - timedelta(days=1),
            anchor_event.start.date(),
            anchor_event.start.date() + timedelta(days=1),
        ],
    )
    period_parts = [
        sun_event
        for sun_event in sun_event_lookup.events
        if sun_event.kind in period_part_kinds
        and abs(sun_event.start - anchor_event.start) <= _SUN_PERIOD_PART_MAXIMUM_DISTANCE
    ]
    period_starts = [period_part.start for period_part in period_parts]
    period_ends = [period_part.end or period_part.start for period_part in period_parts]
    return _FollowedSunEventSearch(
        sun_event=SunEvent(
            kind=anchor_event.kind,
            label=anchor_event.label,
            start=min([anchor_event.start, *period_starts]),
            end=max([anchor_event.start, *period_ends]),
        )
    )


def _find_followed_sun_event(
    *,
    sun_event_kind: str,
    observer: Observer,
    timezone: ZoneInfo,
    shoot_date: date,
) -> _FollowedSunEventSearch:
    """Find the occurrence of a sun event that belongs to the shoot date.

    Astral gives each event to the calendar date it falls on. A morning event
    belongs to the shoot date. An evening event belongs to the evening of the
    shoot date, which is the first one at or after 12:00 local on that date.
    Near the poles in midsummer the sunset is after midnight, so "sunset on 21
    June" in Reykjavik is the 00:02 sunset on 22 June. Taking the one on 21
    June would put the window 24 hours early, in the small hours of the shoot
    date instead of its night. The next calendar date is searched only for
    evening events.

    Args:
        sun_event_kind: The event the window follows.
        observer: The place the sun is seen from.
        timezone: The place's timezone, so the times are local.
        shoot_date: The calendar date the person named.

    Returns:
        The event, or the reason there is none on that day.
    """
    is_evening_event = sun_event_kind in _EVENING_SUN_EVENT_KINDS
    searched_dates = [shoot_date]
    if is_evening_event:
        searched_dates.append(shoot_date + timedelta(days=1))
    sun_event_lookup = look_up_sun_events_for_dates(
        observer=observer, timezone=timezone, event_dates=searched_dates
    )
    events_of_the_followed_kind = [
        sun_event
        for sun_event in sun_event_lookup.events
        if sun_event.kind == sun_event_kind
    ]
    if is_evening_event:
        shoot_date_noon = datetime.combine(
            date=shoot_date, time=time(hour=12), tzinfo=timezone
        )
        events_on_the_shoot_day = [
            sun_event
            for sun_event in events_of_the_followed_kind
            if sun_event.start >= shoot_date_noon
        ]
    else:
        events_on_the_shoot_day = [
            sun_event
            for sun_event in events_of_the_followed_kind
            if sun_event.start.date() == shoot_date
        ]
    if events_on_the_shoot_day:
        return _FollowedSunEventSearch(sun_event=events_on_the_shoot_day[0])
    missing_followed_events = [
        missing_event
        for missing_event in sun_event_lookup.missing_events
        if missing_event.kind == sun_event_kind
    ]
    if missing_followed_events:
        return _FollowedSunEventSearch(
            unavailable_reason=missing_followed_events[0].reason
        )
    readable_event_name = sun_event_kind.replace("_", " ")
    return _FollowedSunEventSearch(
        unavailable_reason=f"There is no {readable_event_name} on the shoot day."
    )


def _local_clock_time_to_the_minute(*, moment: datetime) -> time:
    """Return the moment's local clock time with the seconds cut off.

    A shoot window is planned in minutes, and the schedule card shows minutes,
    so 17:43:42 is stored as 17:43:00.
    """
    return moment.time().replace(second=0, microsecond=0)
