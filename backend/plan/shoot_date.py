"""Turn a relative day into a calendar date in the shoot city's timezone.

`resolve_shoot_date` is the step after place resolution.
`ShootSchedule.relative_day` holds a day count or a weekday that Claude copied
from the sentence. This function writes `shoot_date` from that shape and
clears `relative_day`. It waits for a timezone because the city's local
date can differ from the server's date, and the model is not asked to
guess that date. These are plain functions because they remember nothing
between calls, and the clock is passed in so a test can pin the date.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from backend.schemas.models import RelativeDay, ShootSchedule, WeekdayName

WEEKDAY_NAMES: tuple[WeekdayName, ...] = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)


def resolve_shoot_date(
    *,
    shoot_schedule: ShootSchedule,
    destination_timezone: str | None,
    now: datetime,
) -> ShootSchedule:
    """Return the schedule with its relative day turned into a calendar date when a timezone exists.

    A schedule object with no `relative_day` is returned as it is. A
    missing timezone is also returned as it is, so the day the user
    named stays stored and a later message can compute the date. When
    both are present, `shoot_date` is the destination city's date plus
    the day count, or the named weekday, and `relative_day` is cleared
    so the plan has one day.

    Args:
        shoot_schedule: The merged schedule for this message.
        destination_timezone: IANA name of the shoot city's timezone,
            or None when the place is not stored yet.
        now: The current instant. The destination timezone owns the
            calendar date.

    Returns:
        The schedule with `shoot_date` set and `relative_day` cleared, or the
        same schedule when the date cannot be computed yet.
    """
    relative_day = shoot_schedule.relative_day
    if relative_day is None or destination_timezone is None:
        return shoot_schedule
    destination_now = now.astimezone(ZoneInfo(destination_timezone))
    shoot_date = calendar_date_for_relative_day(
        relative_day=relative_day,
        destination_date=destination_now.date(),
    )
    return shoot_schedule.model_copy(
        update={"shoot_date": shoot_date, "relative_day": None}
    )


def calendar_date_for_relative_day(
    *, relative_day: RelativeDay, destination_date: date
) -> date:
    """Return the calendar date the relative day names.

    A day count is added to the destination date. A weekday uses `this`
    as the next time that weekday happens, including today, and `next`
    as seven days after that.

    Args:
        relative_day: The day count or weekday Claude stored.
        destination_date: Today's date in the shoot city's timezone.

    Returns:
        The calendar date for that relative day.

    Raises:
        ValueError: The weekday shape is incomplete. Validation on
            `RelativeDay` rejects that shape before this function runs.
    """
    if relative_day.offset_days is not None:
        return destination_date + timedelta(days=relative_day.offset_days)
    weekday_name = relative_day.weekday
    if weekday_name is None:
        raise ValueError("relative_day needs offset_days, or both weekday and occurrence")
    weekday_index = WEEKDAY_NAMES.index(weekday_name)
    days_until_this_weekday = (weekday_index - destination_date.weekday()) % 7
    if relative_day.occurrence == "next":
        days_until_weekday = days_until_this_weekday + 7
    else:
        days_until_weekday = days_until_this_weekday
    return destination_date + timedelta(days=days_until_weekday)
