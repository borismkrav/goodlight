"""Read a plan's confirmed shoot window and turn clock times into minutes of the shoot day.

The shoot window is the span of hours the photographer booked (`window_start_local`
to `window_end_local` on the plan's confirmed schedule). The Shoot Day schedule
stores every block as minutes counted from midnight on the shoot date, so a block
can run past midnight (see `planner.timeline_entry`). The functions here connect
the two: `read_shoot_window` and `find_confirmed_shoot_window` read the window
from a schedule or a plan, `ShootWindowTimes` says on which day its start and
end fall, `minute_of_shoot_day_for_clock_time` turns a clock time such as
`01:00` into the right minute for that window, and the `format_*` functions word
minutes the same way in every text Claude reads. One module owns the rule, so
the charts, the "is this shoot over" check, the service that stores blocks, and
the session tools that describe them never disagree about what `01:00` means on a
night shoot. The frontend mirrors it in `frontend/src/schedule/scheduleMinutes.ts`,
and the view `planner.plans_with_current_pairing` uses the same rule for
`is_past`.

The rule: the start is on the shoot date, or on the next day when
`window_starts_next_day` is set (a sunset after midnight near the Arctic). The
end is after the start, so an end clock time at or before the start clock time
is on the day after the start (22:00 to 01:00).

The functions remember nothing between calls, so they stay at module level.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from backend.schemas.models import Plan, ShootSchedule

MINUTES_PER_DAY = 1440


def _minutes_since_midnight(*, clock_time: time) -> int:
    """Count the minutes from midnight to a clock time, so 17:30 is 1050."""
    return clock_time.hour * 60 + clock_time.minute


@dataclass(frozen=True)
class ShootWindowTimes:
    """The clock times a shoot window starts and ends, and the day its start falls on.

    Attributes:
        start_local: The clock time the shoot starts, in the shoot city.
        end_local: The clock time the shoot ends. It is at or before
            `start_local` when the window runs past midnight.
        starts_next_day: True when the start is on the day after the shoot
            date, such as a sunset at 00:02 on the night of the shoot date.
    """

    start_local: time
    end_local: time
    starts_next_day: bool = False

    def runs_past_midnight(self) -> bool:
        """Say whether the window ends on the day after it starts (23:00 to 01:00).

        An end equal to the start counts too: the window is then a full day,
        not an empty one, the same as `planner.plans_with_current_pairing`
        reads it.
        """
        return self.end_local <= self.start_local

    def start_minute_of_shoot_day(self) -> int:
        """Return the start as minutes from midnight on the shoot date."""
        start_day_offset = 1 if self.starts_next_day else 0
        return start_day_offset * MINUTES_PER_DAY + _minutes_since_midnight(
            clock_time=self.start_local
        )

    def end_minute_of_shoot_day(self) -> int:
        """Return the end as minutes from midnight on the shoot date, always after the start."""
        end_day_offset = 1 if self.starts_next_day else 0
        if self.runs_past_midnight():
            end_day_offset += 1
        return end_day_offset * MINUTES_PER_DAY + _minutes_since_midnight(
            clock_time=self.end_local
        )

    def build_local_datetimes(
        self, *, shoot_date: date, timezone: ZoneInfo
    ) -> tuple[datetime, datetime]:
        """Turn the window into its start and end instants in the shoot city.

        Each instant is the clock time on its own calendar day, so a window
        across a daylight saving change still starts and ends at the clock
        times the person planned.

        Args:
            shoot_date: The calendar date the schedule names.
            timezone: The shoot city's timezone.

        Returns:
            The start and the end, in that timezone.
        """
        start_date = shoot_date + timedelta(
            days=self.start_minute_of_shoot_day() // MINUTES_PER_DAY
        )
        end_date = shoot_date + timedelta(
            days=self.end_minute_of_shoot_day() // MINUTES_PER_DAY
        )
        window_start = datetime.combine(
            date=start_date, time=self.start_local, tzinfo=timezone
        )
        window_end = datetime.combine(date=end_date, time=self.end_local, tzinfo=timezone)
        return window_start, window_end


def read_shoot_window(*, shoot_schedule: ShootSchedule) -> ShootWindowTimes | None:
    """Read a schedule's window, or None when it lacks the start or the end time.

    Args:
        shoot_schedule: Any schedule, confirmed or not.

    Returns:
        The window's clock times and the day its start falls on, or None.
    """
    if shoot_schedule.window_start_local is None or shoot_schedule.window_end_local is None:
        return None
    return ShootWindowTimes(
        start_local=shoot_schedule.window_start_local,
        end_local=shoot_schedule.window_end_local,
        starts_next_day=shoot_schedule.window_starts_next_day,
    )


def find_confirmed_shoot_window(*, plan: Plan) -> ShootWindowTimes | None:
    """Read the plan's confirmed shoot window, or None when it has none.

    A plan that is still collecting its first schedule, or whose current
    schedule is a draft, has no window to read yet.

    Args:
        plan: The stored plan.

    Returns:
        The window's start and end clock times, or None when the plan has no
        confirmed schedule with both times.
    """
    shoot_schedule = plan.shoot_schedule
    has_confirmed_schedule = (
        plan.plan_status != "shoot_schedule"
        and plan.shoot_schedule_status == "confirmed"
    )
    if not has_confirmed_schedule or shoot_schedule is None:
        return None
    return read_shoot_window(shoot_schedule=shoot_schedule)


def minute_of_shoot_day_for_clock_time(
    *, clock_time: time, shoot_window: ShootWindowTimes | None
) -> int:
    """Turn a clock time into minutes counted from midnight on the shoot date.

    Claude and the person write times as `HH:MM`, but the schedule stores minutes
    from midnight on the shoot date. On an ordinary window the two agree (17:00
    is minute 1020). On a window that runs past midnight (23:00 to 01:00), a time
    before the window's start can only be on the next morning, so 00:30 is minute
    1470 and not minute 30. On a window that starts the next day (a sunset at
    00:02), every time is on that next day, so 00:15 is minute 1455. Without a
    window there is nothing to compare against, so the time is read on the shoot
    date itself.

    Args:
        clock_time: The clock time written by the person or Claude.
        shoot_window: The plan's confirmed shoot window, or None when it has none.

    Returns:
        The minute of the shoot day. It is below 2880, the schedule's limit,
        for every window a plan can have.
    """
    minute_of_clock_day = _minutes_since_midnight(clock_time=clock_time)
    if shoot_window is None:
        return minute_of_clock_day
    day_offset = 1 if shoot_window.starts_next_day else 0
    start_minute_of_clock_day = _minutes_since_midnight(clock_time=shoot_window.start_local)
    is_morning_after_the_start = (
        shoot_window.runs_past_midnight()
        and minute_of_clock_day < start_minute_of_clock_day
    )
    if is_morning_after_the_start:
        day_offset += 1
    return day_offset * MINUTES_PER_DAY + minute_of_clock_day


def format_shoot_window_clock_range(*, shoot_window: ShootWindowTimes) -> str:
    """Write a window as `17:30 to 19:00`, and say so when it starts after midnight.

    The person and Claude read the window as two clock times. A window that
    starts on the day after the shoot date (a sunset at 00:02) would read as
    the small hours of the shoot date without the note, so the note is part of
    the one wording every message uses.

    Args:
        shoot_window: The window to describe.

    Returns:
        Text such as `00:02 to 00:32 (after midnight, on the night of the shoot date)`.
    """
    clock_range = f"{shoot_window.start_local:%H:%M} to {shoot_window.end_local:%H:%M}"
    if not shoot_window.starts_next_day:
        return clock_range
    return f"{clock_range} (after midnight, on the night of the shoot date)"


def format_minute_of_shoot_day_as_clock(*, minute_of_shoot_day: int) -> str:
    """Write a minute of the shoot day as the clock time `17:30`.

    A minute past midnight (1500) reads as the next morning's `01:00`, because
    the person reads a clock and not a count of minutes.

    Args:
        minute_of_shoot_day: Minutes from midnight on the shoot date.

    Returns:
        The clock time as `HH:MM`.
    """
    minute_of_clock_day = minute_of_shoot_day % MINUTES_PER_DAY
    return f"{minute_of_clock_day // 60:02d}:{minute_of_clock_day % 60:02d}"


def format_minute_range_for_claude(
    *, start_minute_of_shoot_day: int, end_minute_of_shoot_day: int
) -> str:
    """Write a block's times as `17:15-18:00`, the form Claude and the person both read.

    Args:
        start_minute_of_shoot_day: Minutes from midnight on the shoot date to the start.
        end_minute_of_shoot_day: Minutes from midnight on the shoot date to the end.

    Returns:
        The two clock times joined by a dash.
    """
    start_text = format_minute_of_shoot_day_as_clock(
        minute_of_shoot_day=start_minute_of_shoot_day
    )
    end_text = format_minute_of_shoot_day_as_clock(
        minute_of_shoot_day=end_minute_of_shoot_day
    )
    return f"{start_text}-{end_text}"
