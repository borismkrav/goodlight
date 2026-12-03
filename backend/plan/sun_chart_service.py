"""Build the sun chart and the shoot day's sun events for a plan's approved location and shoot window.

`SunChartService` loads the plan's window from `shoot_chart_window.py` (the
place and range it shares with the weather chart) and asks Astral where the sun is every few minutes
around the shoot. It also adds the day's sunrise, sunset, golden hour, and
blue hour from `backend/bin/sun_events.py`. The browser draws the chart and
the compass from the result and does no sun math itself. Nothing is stored: the answer depends only on place,
date, and window, so computing it on each request can never go stale after the
user edits the schedule.

The functions below the class remember nothing between calls, so they stay at
module level. The service exists only because it holds the two collaborators
that read the plan and the cached city.
"""

from datetime import datetime, timedelta
from math import radians, tan
from uuid import UUID
from zoneinfo import ZoneInfo

from astral import Observer
from astral.sun import elevation

from backend.bin.sun_events import look_up_sun_events_for_dates, sun_azimuth_degrees_at
from backend.place.place_resolution_service import PlaceResolutionService
from backend.plan.plan_service import PlanService
from backend.plan.shoot_chart_window import (
    ShootChartWindow,
    list_local_dates_between,
    load_shoot_chart_window,
)
from backend.schemas.sun_chart_models import (
    ShootDay,
    SunChart,
    SunChartEvent,
    SunChartPoint,
)
from backend.schemas.sun_models import SunEvent

# How often the sun is sampled for the curve. Five minutes keeps the curve
# smooth to the eye, and a day's worth is only a few hundred points.
SAMPLE_INTERVAL_MINUTES = 5

# A sun this low casts a shadow so long that the ratio is meaningless, and
# 1 / tan(elevation) grows without limit as the elevation reaches 0.
MINIMUM_ELEVATION_FOR_SHADOW_DEGREES = 0.5


class SunChartService:
    """Answer the sun chart route for one plan."""

    def __init__(
        self,
        *,
        plan_service: PlanService,
        place_resolution_service: PlaceResolutionService,
    ) -> None:
        """Store the services that read the plan and the cached city.

        Args:
            plan_service: Loads the plan with its schedule and approved location.
            place_resolution_service: Reads the cached city for its timezone.
        """
        self._plan_service = plan_service
        self._place_resolution_service = place_resolution_service

    def build_sun_chart(self, *, plan_id: UUID) -> SunChart:
        """Compute the sun chart for the plan's approved location and shoot window.

        Args:
            plan_id: The plan to build the chart for.

        Returns:
            The sampled sun positions and the day's key events.

        Raises:
            PlanNotFound: No plan has this id.
            ChartUnavailable: The plan has no approved location, or its
                schedule lacks a date or a time window.
        """
        shoot_chart_window = load_shoot_chart_window(
            plan_service=self._plan_service,
            place_resolution_service=self._place_resolution_service,
            plan_id=plan_id,
        )
        return build_sun_chart_from_window(shoot_chart_window=shoot_chart_window)

    def build_shoot_day(self, *, plan_id: UUID) -> ShootDay:
        """Compute the whole shoot day's sun events for the plan's approved location.

        The Day tab draws these on its strip. It needs the same place, date, and
        window as the sun chart, so this reads them the same way.

        Args:
            plan_id: The plan to build the day for.

        Returns:
            Every sun event of the shoot date and the confirmed window.

        Raises:
            PlanNotFound: No plan has this id.
            ChartUnavailable: The plan has no approved location, or its
                schedule lacks a date or a time window.
        """
        shoot_chart_window = load_shoot_chart_window(
            plan_service=self._plan_service,
            place_resolution_service=self._place_resolution_service,
            plan_id=plan_id,
        )
        return build_shoot_day_from_window(shoot_chart_window=shoot_chart_window)


def build_shoot_day_from_window(*, shoot_chart_window: ShootChartWindow) -> ShootDay:
    """List every sun event of the shoot date, with the confirmed shoot window.

    The Day tab places shots and timeline steps on the sun, and a shot may need
    a light that is hours away from the window (morning blue hour for an
    evening shoot). The whole shoot date is returned, where the chart's event
    list is cut to the chart range, so the Day tab reads this.

    A window that runs past midnight also searches the next date, because Astral
    gives an event to the date it falls on: the sunset at 00:02 on 22 June
    belongs to 22 June. Only the next date's events that touch the window are
    kept, so the next morning's sunrise does not appear on an evening shoot.

    Args:
        shoot_chart_window: The place, date, and window of the plan.

    Returns:
        The date's events, the window, and each event that does not happen,
        in the shoot city's timezone.
    """
    observer = Observer(
        latitude=shoot_chart_window.latitude, longitude=shoot_chart_window.longitude
    )
    sun_event_lookup = look_up_sun_events_for_dates(
        observer=observer,
        timezone=ZoneInfo(shoot_chart_window.timezone_name),
        event_dates=list_local_dates_between(
            first_moment=shoot_chart_window.shoot_window_start,
            last_moment=shoot_chart_window.shoot_window_end,
        ),
    )
    events_of_shoot_date_or_window = [
        sun_event
        for sun_event in sun_event_lookup.events
        if _belongs_to_shoot_day(
            sun_event=sun_event, shoot_chart_window=shoot_chart_window
        )
    ]
    return ShootDay(
        timezone_name=shoot_chart_window.timezone_name,
        shoot_date=shoot_chart_window.shoot_date,
        shoot_window_start=shoot_chart_window.shoot_window_start,
        shoot_window_end=shoot_chart_window.shoot_window_end,
        events=events_of_shoot_date_or_window,
        missing_events=sun_event_lookup.missing_events,
    )


def _belongs_to_shoot_day(
    *, sun_event: SunEvent, shoot_chart_window: ShootChartWindow
) -> bool:
    """Say whether the event falls on the shoot date or touches the shoot window.

    Args:
        sun_event: An event of the shoot date or of the date after it.
        shoot_chart_window: The place, date, and window of the plan.

    Returns:
        True when the event starts on the shoot date or overlaps the window.
    """
    falls_on_shoot_date = sun_event.start.date() == shoot_chart_window.shoot_date
    touches_shoot_window = _touches_range(
        start=sun_event.start,
        end=sun_event.end,
        range_start=shoot_chart_window.shoot_window_start,
        range_end=shoot_chart_window.shoot_window_end,
    )
    return falls_on_shoot_date or touches_shoot_window


def build_sun_chart_from_window(*, shoot_chart_window: ShootChartWindow) -> SunChart:
    """Sample the sun and list its events over an already-built chart window.

    Args:
        shoot_chart_window: The place, date, and padded range to draw.

    Returns:
        The chart for that window.
    """
    observer = Observer(
        latitude=shoot_chart_window.latitude, longitude=shoot_chart_window.longitude
    )
    sun_event_lookup = look_up_sun_events_for_dates(
        observer=observer,
        timezone=ZoneInfo(shoot_chart_window.timezone_name),
        event_dates=list_local_dates_between(
            first_moment=shoot_chart_window.chart_start,
            last_moment=shoot_chart_window.chart_end,
        ),
    )
    return SunChart(
        timezone_name=shoot_chart_window.timezone_name,
        latitude=shoot_chart_window.latitude,
        longitude=shoot_chart_window.longitude,
        shoot_window_start=shoot_chart_window.shoot_window_start,
        shoot_window_end=shoot_chart_window.shoot_window_end,
        chart_start=shoot_chart_window.chart_start,
        chart_end=shoot_chart_window.chart_end,
        points=sample_sun_points(
            observer=observer,
            chart_start=shoot_chart_window.chart_start,
            chart_end=shoot_chart_window.chart_end,
        ),
        events=mark_events_touching_chart(
            sun_events=sun_event_lookup.events,
            chart_start=shoot_chart_window.chart_start,
            chart_end=shoot_chart_window.chart_end,
            shoot_window_start=shoot_chart_window.shoot_window_start,
            shoot_window_end=shoot_chart_window.shoot_window_end,
        ),
        missing_events=sun_event_lookup.missing_events,
    )


def sample_sun_points(
    *, observer: Observer, chart_start: datetime, chart_end: datetime
) -> list[SunChartPoint]:
    """Ask Astral for the sun's position every `SAMPLE_INTERVAL_MINUTES`.

    The last point is exactly `chart_end`, so the curve reaches the right edge
    of the chart even when the range is not a multiple of the interval.

    Args:
        observer: The place the sun is seen from.
        chart_start: First moment to sample.
        chart_end: Last moment to sample.

    Returns:
        One point for each sampled moment, oldest first.
    """
    sampled_moments: list[datetime] = []
    next_moment = chart_start
    while next_moment < chart_end:
        sampled_moments.append(next_moment)
        next_moment += timedelta(minutes=SAMPLE_INTERVAL_MINUTES)
    sampled_moments.append(chart_end)
    return [
        _sun_point_at(observer=observer, moment=moment) for moment in sampled_moments
    ]


def _sun_point_at(*, observer: Observer, moment: datetime) -> SunChartPoint:
    """Build the point for one moment from Astral's elevation and azimuth."""
    elevation_degrees = elevation(observer=observer, dateandtime=moment)
    return SunChartPoint(
        time=moment,
        elevation_degrees=round(elevation_degrees, 2),
        azimuth_degrees=sun_azimuth_degrees_at(observer=observer, moment=moment),
        shadow_length_ratio=shadow_length_ratio_for(
            elevation_degrees=elevation_degrees
        ),
    )


def shadow_length_ratio_for(*, elevation_degrees: float) -> float | None:
    """Return how many times its own height a shadow is at this sun elevation.

    A vertical object of height 1 casts a shadow of length 1 / tan(elevation).
    At 45 degrees the shadow equals the object's height, and it grows as the sun
    sinks. Below `MINIMUM_ELEVATION_FOR_SHADOW_DEGREES` there is no useful
    number, so the answer is None and the screen shows a dash.

    Args:
        elevation_degrees: Height of the sun above the horizon.

    Returns:
        The shadow length divided by the object's height, rounded to one
        decimal place, or None when the sun is too low to give a number.
    """
    if elevation_degrees < MINIMUM_ELEVATION_FOR_SHADOW_DEGREES:
        return None
    return round(1 / tan(radians(elevation_degrees)), 1)


def mark_events_touching_chart(
    *,
    sun_events: list[SunEvent],
    chart_start: datetime,
    chart_end: datetime,
    shoot_window_start: datetime,
    shoot_window_end: datetime,
) -> list[SunChartEvent]:
    """Keep the sun events that touch the chart, and mark those in the shoot window.

    The events themselves come from `look_up_sun_events_for_dates`, which the
    session's `get_shoot_schedule` tool also uses for the sun times it gives
    Claude. This adds only the chart's two questions: does the event touch the
    chart, and does it touch the shoot window.

    Args:
        sun_events: The events of every date the chart covers.
        chart_start: First moment on the chart.
        chart_end: Last moment on the chart.
        shoot_window_start: When the shoot starts.
        shoot_window_end: When the shoot ends.

    Returns:
        The events that overlap the chart range, in the order given.
    """
    events_on_chart: list[SunChartEvent] = []
    for sun_event in sun_events:
        touches_chart = _touches_range(
            start=sun_event.start,
            end=sun_event.end,
            range_start=chart_start,
            range_end=chart_end,
        )
        if not touches_chart:
            continue
        events_on_chart.append(
            SunChartEvent(
                **sun_event.model_dump(),
                overlaps_shoot_window=_touches_range(
                    start=sun_event.start,
                    end=sun_event.end,
                    range_start=shoot_window_start,
                    range_end=shoot_window_end,
                ),
            )
        )
    return events_on_chart


def _touches_range(
    *,
    start: datetime,
    end: datetime | None,
    range_start: datetime,
    range_end: datetime,
) -> bool:
    """Return True when a moment or a period shares time with the range.

    Args:
        start: When the moment happens, or when the period begins.
        end: When the period ends, or None for a single moment.
        range_start: First moment of the range.
        range_end: Last moment of the range.
    """
    last_moment = end if end is not None else start
    return start <= range_end and last_moment >= range_start
