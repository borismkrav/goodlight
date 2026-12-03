"""Hold the setup and helpers that more than one service class needs.

`BaseService` is the parent class of the service classes that share code.
When two services need the same step, the step goes here once, so the copies
cannot drift apart and a fix lands in every service at the same time. Today
it holds the clock: a clock is a function that returns the current instant,
which `SessionService`, `ShootScheduleService`, and `GearService` each take as an
optional `clock` argument so a test can pin the time.
"""

from collections.abc import Callable
from datetime import UTC, datetime

from backend.schemas.models import ClientClock


def _utc_now() -> datetime:
    """Return the current instant in UTC, the clock a service uses when no test pinned one."""
    return datetime.now(tz=UTC)


CURRENT_TIME_LINE = "The current date and time is {current_time_text}."


class BaseService:
    """Give a service the injected clock and the helpers every service shares.

    A subclass passes its optional `clock` argument to `__init__` and reads
    the time with `self._clock()`, never with `datetime.now`, so a test that
    injects a fixed clock controls every instant the service uses.
    """

    def __init__(self, *, clock: Callable[[], datetime] | None = None) -> None:
        """Keep the injected clock, or UTC now when none was passed.

        Args:
            clock: Returns the current instant. Tests pass a fixed one.
        """
        self._clock = clock if clock is not None else _utc_now

    def _describe_current_time(self, *, client_clock: ClientClock | None) -> str:
        """Write the current time as a system prompt states it, in the visitor's timezone when known.

        Claude has no clock of its own, so a prompt must state the date before
        Claude can turn "Saturday" or "tomorrow" into a calendar date. Every
        prompt states it in this one format, so Claude reads the date the same
        way in each session. The visitor's clock comes from the browser. When the
        browser sent none, the service clock is stated in UTC.

        Args:
            client_clock: The visitor's time and timezone, or None.

        Returns:
            Text such as `Friday 2026-10-16 14:05 (UTC offset -0400, America/New_York)`.
        """
        if client_clock is None:
            current_time = self._clock()
            timezone_name = "UTC"
        else:
            current_time = client_clock.local_time
            timezone_name = client_clock.timezone_name
        return f"{current_time:%A %Y-%m-%d %H:%M} (UTC offset {current_time:%z}, {timezone_name})"

    def _build_current_time_line(self, *, client_clock: ClientClock | None) -> str:
        """Write the one sentence that tells Claude today's date, for a prompt or a trailing system message.

        Claude cannot answer "this month" or "tomorrow" without a date, and a
        call that was not told the date says it cannot see it. Every call
        that reads the user's words about a day builds the sentence here, so
        the wording is the same in each call.

        Args:
            client_clock: The visitor's time and timezone, or None to state the
                service clock in UTC.

        Returns:
            Text such as `The current date and time is Friday 2026-10-16 14:05 (UTC offset -0400, America/New_York).`
        """
        return CURRENT_TIME_LINE.format(
            current_time_text=self._describe_current_time(client_clock=client_clock)
        )
