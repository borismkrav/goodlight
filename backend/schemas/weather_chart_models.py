"""Response models for the weather chart on the plan screen.

`WeatherChartService` fills these from Open-Meteo for the plan's approved
location and the same padded range as the sun chart. They live in their own
module, like `sun_chart_models.py`, because only the weather chart route and
its service use them. Values are in Open-Meteo's default units: degrees
Celsius, kilometres per hour, metres, and percent. Every time is timezone-aware and in
the shoot city's timezone.
"""

from datetime import datetime

from pydantic import BaseModel


class WeatherChartPoint(BaseModel):
    """The weather at one 15-minute moment.

    Temperature, wind, visibility, and precipitation probability come from Open-Meteo's 15-minute data.
    Open-Meteo has no 15-minute cloud cover, so the four cloud numbers are
    its hourly values, interpolated in a straight line between the hours on
    either side. A null means the provider left that value out, which is
    different from a measured zero.

    Attributes:
        time: The moment, in the shoot city's timezone.
        temperature_c: Air temperature at 2 metres, in degrees Celsius.
        cloud_cover_percent: Share of the sky covered by cloud, 0 to 100.
        cloud_cover_low_percent: Share covered by low cloud (below about 2 km).
        cloud_cover_mid_percent: Share covered by mid-level cloud.
        cloud_cover_high_percent: Share covered by high cloud such as cirrus.
        wind_speed_kmh: Wind speed at 10 metres, in kilometres per hour.
        wind_direction_degrees: Where the wind comes from, clockwise from north.
        wind_gusts_kmh: Gust speed at 10 metres, in kilometres per hour.
        visibility_meters: How far you can see, in metres.
        precipitation_probability_percent: Chance of measurable rain or snow
            in this 15-minute slot, 0 to 100.
    """

    time: datetime
    temperature_c: float | None
    cloud_cover_percent: float | None
    cloud_cover_low_percent: float | None
    cloud_cover_mid_percent: float | None
    cloud_cover_high_percent: float | None
    wind_speed_kmh: float | None
    wind_direction_degrees: float | None
    wind_gusts_kmh: float | None
    visibility_meters: float | None
    precipitation_probability_percent: float | None


class WeatherChart(BaseModel):
    """Everything the weather graph and its cards draw for one plan.

    The range matches the sun chart's, so the two graphs share one time axis
    and one scrubber.

    Attributes:
        timezone_name: IANA timezone of the shoot city.
        latitude: Latitude the forecast is for.
        longitude: Longitude the forecast is for.
        shoot_window_start: When the shoot starts.
        shoot_window_end: When the shoot ends.
        chart_start: First moment on the chart's time axis.
        chart_end: Last moment on the chart's time axis.
        points: The forecast every 15 minutes, oldest first. The first point
            can be up to 15 minutes before `chart_start` and the last up to 15
            minutes after `chart_end`, so the curve reaches both edges.
    """

    timezone_name: str
    latitude: float
    longitude: float
    shoot_window_start: datetime
    shoot_window_end: datetime
    chart_start: datetime
    chart_end: datetime
    points: list[WeatherChartPoint]
