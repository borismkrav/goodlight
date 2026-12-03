"""Response models for the sun chart on the plan screen.

`SunChartService` fills these from Astral's sun geometry for the plan's
approved location and shoot window. They live in their own module, like
`gear_models.py`, because only the sun chart route and its service use them.
Every time is timezone-aware and in the shoot city's timezone, so the browser
can draw the same clock the photographer will see on location.
"""

from datetime import date, datetime

from pydantic import BaseModel

from backend.schemas.sun_models import MissingSunEvent, SunEvent


class SunChartPoint(BaseModel):
    """The sun's position at one sampled moment.

    The chart draws a curve through these points, and the draggable sun reads
    the point nearest the drag. The shadow numbers are stored here so the
    browser only displays them and does not repeat the trigonometry.

    Attributes:
        time: The sampled moment, in the shoot city's timezone.
        elevation_degrees: Height of the sun above the horizon. Negative
            means the sun is below the horizon.
        azimuth_degrees: Compass bearing of the sun, clockwise from north,
            so 90 is east and 270 is west.
        shadow_length_ratio: Length of a shadow divided by the height of what
            casts it, or null while the sun is at or below the horizon, when
            no direct shadow exists.
    """

    time: datetime
    elevation_degrees: float
    azimuth_degrees: float
    shadow_length_ratio: float | None


class SunChartEvent(SunEvent):
    """A sun event as the chart draws it, with a flag for the shoot window.

    Attributes:
        overlaps_shoot_window: True when the moment or period touches the
            shoot window, so the screen can highlight what the shoot will see.
    """

    overlaps_shoot_window: bool


class SunChart(BaseModel):
    """Everything the sun chart and the compass draw for one plan.

    The chart range is the shoot window plus some time on both sides, so the
    photographer sees the light just before and after the shoot.

    Attributes:
        timezone_name: IANA timezone of the shoot city.
        latitude: Latitude the sun was computed for.
        longitude: Longitude the sun was computed for.
        shoot_window_start: When the shoot starts.
        shoot_window_end: When the shoot ends.
        chart_start: First moment on the chart's time axis.
        chart_end: Last moment on the chart's time axis.
        points: Sun positions from `chart_start` to `chart_end`, oldest first.
        events: Sunrise, sunset, golden hours, and blue hours that touch the
            chart range, earliest first. A shoot that runs past midnight
            includes the next date's events that fall in the range.
        missing_events: Each event that does not happen on the dates the
            chart covers, with the reason, such as the midnight sun.
    """

    timezone_name: str
    latitude: float
    longitude: float
    shoot_window_start: datetime
    shoot_window_end: datetime
    chart_start: datetime
    chart_end: datetime
    points: list[SunChartPoint]
    events: list[SunChartEvent]
    missing_events: list[MissingSunEvent]


class ShootDay(BaseModel):
    """The whole shoot day's sun events and the confirmed shoot window, for the Day tab.

    The sun chart only covers the shoot window plus an hour on each side, so
    it leaves out the morning events of an evening shoot. The Day tab draws
    the whole day and places a shot on the light it needs (such as morning
    blue hour), so it needs every event of the date, not only the ones near
    the window.

    Attributes:
        timezone_name: IANA timezone of the shoot city.
        shoot_date: The calendar date of the shoot, in that timezone.
        shoot_window_start: When the confirmed shoot window starts.
        shoot_window_end: When the confirmed shoot window ends. It is on the
            next calendar day for a window that runs past midnight.
        events: Every sunrise, sunset, golden hour, and blue hour of the shoot
            date, earliest first, and for a window that runs past midnight the
            next date's events that touch the window. An event that does not
            happen at this latitude on those dates is not here but in
            `missing_events`.
        missing_events: Each event that does not happen on those dates, with
            the reason, such as the midnight sun.
    """

    timezone_name: str
    shoot_date: date
    shoot_window_start: datetime
    shoot_window_end: datetime
    events: list[SunEvent]
    missing_events: list[MissingSunEvent]
