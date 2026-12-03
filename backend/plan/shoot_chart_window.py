"""The place, day, and time range that the sun chart and the weather chart share.

Both charts draw the same shoot window plus some padding, and the screen scrubs
them together, so their time axes must match to the minute. This module is the
one place that reads a plan's approved location, schedule, and cached city and
turns them into that range. It keeps no state, so everything here is a
module-level function.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from backend.place.place_resolution_service import PlaceResolutionService
from backend.plan.plan_service import PlanService
from backend.plan.shoot_window import ShootWindowTimes, read_shoot_window

# How much of the day before the shoot starts and after it ends is drawn, so
# the photographer sees the light and weather just outside the window.
CHART_PADDING_MINUTES = 60


class ChartUnavailable(Exception):
    """Raised when a plan does not have what a chart needs yet."""

    def __init__(self, detail: str) -> None:
        """Keep the reason the route returns as HTTP 409.

        Args:
            detail: Why the chart cannot be built, in words the screen can show.
        """
        super().__init__(detail)
        self.detail = detail


@dataclass(frozen=True)
class ShootChartWindow:
    """Where and when a chart is drawn.

    Attributes:
        latitude: Latitude of the shoot.
        longitude: Longitude of the shoot.
        timezone_name: IANA timezone of the shoot city.
        shoot_date: The calendar date of the shoot, in that timezone.
        shoot_window_start: When the shoot starts.
        shoot_window_end: When the shoot ends.
        chart_start: First moment on the chart's time axis.
        chart_end: Last moment on the chart's time axis.
    """

    latitude: float
    longitude: float
    timezone_name: str
    shoot_date: date
    shoot_window_start: datetime
    shoot_window_end: datetime
    chart_start: datetime
    chart_end: datetime


def load_shoot_chart_window(
    *,
    plan_service: PlanService,
    place_resolution_service: PlaceResolutionService,
    plan_id: UUID,
) -> ShootChartWindow:
    """Read a plan and return the window its charts are drawn for.

    A chart is only meaningful once the user approved a place, because the sun
    and the weather depend on where the photographer stands. It also needs the
    shoot date and both clock times, which a confirmed schedule always has.

    Args:
        plan_service: Loads the plan with its schedule and approved location.
        place_resolution_service: Reads the cached city for its timezone.
        plan_id: The plan to build the window for.

    Returns:
        The place, date, and padded time range.

    Raises:
        PlanNotFound: No plan has this id.
        ChartUnavailable: The plan has no approved location, or its schedule
            lacks a date or a time window.
    """
    plan = plan_service.get_plan(plan_id=plan_id)
    shoot_schedule = plan.shoot_schedule
    approved_location = plan.shoot_location
    if approved_location is None or plan.location_approved_at is None:
        raise ChartUnavailable(detail="Approve a location to see this chart.")
    shoot_window = None
    if shoot_schedule is not None:
        shoot_window = read_shoot_window(shoot_schedule=shoot_schedule)
    if shoot_schedule is None or shoot_schedule.shoot_date is None or shoot_window is None:
        raise ChartUnavailable(
            detail="This chart needs a shoot date and a start and end time."
        )
    if plan.locality_id is None:
        raise ChartUnavailable(detail="The plan has no city to take a timezone from.")
    cached_locality = place_resolution_service.get_locality(
        locality_id=plan.locality_id
    )
    if cached_locality is None:
        raise ChartUnavailable(detail="The plan's city is no longer stored.")
    return build_shoot_chart_window(
        latitude=approved_location.latitude,
        longitude=approved_location.longitude,
        timezone_name=cached_locality.timezone_name,
        shoot_date=shoot_schedule.shoot_date,
        shoot_window=shoot_window,
    )


def list_local_dates_between(*, first_moment: datetime, last_moment: datetime) -> list[date]:
    """List every calendar date from the first moment's date to the last moment's date.

    Sun events belong to the date they fall on, so a chart or a window that
    runs past midnight must search each date it touches. A moment's date is read
    in the moment's own timezone, which is the shoot city's.

    Args:
        first_moment: The start of the range, in the shoot city's timezone.
        last_moment: The end of the range, in the same timezone.

    Returns:
        The dates in order, such as the 21st and the 22nd for 22:00 to 01:00.
    """
    covered_dates: list[date] = []
    next_date = first_moment.date()
    while next_date <= last_moment.date():
        covered_dates.append(next_date)
        next_date += timedelta(days=1)
    return covered_dates


def build_shoot_chart_window(
    *,
    latitude: float,
    longitude: float,
    timezone_name: str,
    shoot_date: date,
    shoot_window: ShootWindowTimes,
) -> ShootChartWindow:
    """Combine a date and two clock times into a padded, timezone-aware range.

    `ShootWindowTimes.build_local_datetimes` decides on which day the start
    and the end fall, so a shoot that runs past midnight, or that starts after
    midnight, is drawn on the right night.

    Args:
        latitude: Latitude of the shoot.
        longitude: Longitude of the shoot.
        timezone_name: IANA timezone of the shoot city.
        shoot_date: The calendar date in that timezone.
        shoot_window: The window's clock times and the day its start falls on.

    Returns:
        The window with the chart range padded by `CHART_PADDING_MINUTES`.
    """
    shoot_window_start, shoot_window_end = shoot_window.build_local_datetimes(
        shoot_date=shoot_date, timezone=ZoneInfo(timezone_name)
    )
    return ShootChartWindow(
        latitude=latitude,
        longitude=longitude,
        timezone_name=timezone_name,
        shoot_date=shoot_date,
        shoot_window_start=shoot_window_start,
        shoot_window_end=shoot_window_end,
        chart_start=shoot_window_start - timedelta(minutes=CHART_PADDING_MINUTES),
        chart_end=shoot_window_end + timedelta(minutes=CHART_PADDING_MINUTES),
    )
