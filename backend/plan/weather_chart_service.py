"""Build the weather chart for a plan's approved location and shoot window.

`WeatherChartService` gets the same place and padded time range as the sun
chart from `shoot_chart_window.py`, asks Open-Meteo for the forecast over that
range, and returns one point every 15 minutes. The browser draws the graph and
the cards from the result and does no weather math itself. Nothing is stored:
the forecast changes, so it is fetched on each request.

Open-Meteo has 15-minute temperature, wind, visibility, and chance of rain, but cloud cover only
by the hour. One request asks for both, and the cloud numbers are interpolated
onto the 15-minute grid. Open-Meteo's own 15-minute data is native only in
North America and Central Europe; elsewhere it is interpolated from hourly data.

The functions below the class remember nothing between calls, so they stay at
module level. The service exists only because it holds the three collaborators.
"""

from bisect import bisect_right
from collections.abc import Callable
from datetime import date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

import httpx

from backend.base_service import BaseService
from backend.bin.open_meteo import MAX_FORECAST_DAYS_AHEAD, fetch_forecast_json
from backend.place.place_resolution_service import PlaceResolutionService
from backend.plan.plan_service import PlanService
from backend.plan.shoot_chart_window import (
    ChartUnavailable,
    ShootChartWindow,
    load_shoot_chart_window,
)
from backend.schemas.weather_chart_models import WeatherChart, WeatherChartPoint

SLOT_MINUTES = 15

# Open-Meteo variable names, grouped by the resolution it serves them at.
MINUTELY_VARIABLES = (
    "temperature_2m",
    "wind_speed_10m",
    "wind_direction_10m",
    "wind_gusts_10m",
    "visibility",
    "precipitation_probability",
)
HOURLY_VARIABLES = (
    "cloud_cover",
    "cloud_cover_low",
    "cloud_cover_mid",
    "cloud_cover_high",
)


class ForecastNotYetAvailable(ChartUnavailable):
    """Raised when the shoot is further away than Open-Meteo forecasts."""

    def __init__(self, *, available_on: date) -> None:
        """Keep the first date the forecast can be fetched.

        Args:
            available_on: The day the shoot comes within the forecast horizon.
        """
        super().__init__(
            detail=f"The forecast opens {MAX_FORECAST_DAYS_AHEAD} days before the shoot."
        )
        self.available_on = available_on


class WeatherChartService(BaseService):
    """Answer the weather chart route for one plan."""

    def __init__(
        self,
        *,
        plan_service: PlanService,
        place_resolution_service: PlaceResolutionService,
        http_client: httpx.Client,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        """Store the services that read the plan and the client that calls Open-Meteo.

        Args:
            plan_service: Loads the plan with its schedule and approved location.
            place_resolution_service: Reads the cached city for its timezone.
            http_client: Sends the forecast request. A test passes one with a
                mock transport so nothing touches the network.
            clock: Returns the current instant, which decides "today" for the
                forecast horizon check. A test passes a fixed one.
        """
        super().__init__(clock=clock)
        self._plan_service = plan_service
        self._place_resolution_service = place_resolution_service
        self._http_client = http_client

    def build_weather_chart(self, *, plan_id: UUID) -> WeatherChart:
        """Fetch the forecast for the plan's approved location and shoot window.

        Before calling Open-Meteo, the method checks that the last day of the
        chart range is within `MAX_FORECAST_DAYS_AHEAD` days of today in the
        shoot city. The request sends that day as `end_date`, and Open-Meteo
        answers a later date with a 400, which the screen could only show as a
        raw provider error. Raising `ForecastNotYetAvailable` instead lets the
        screen say on which date the forecast opens.

        Args:
            plan_id: The plan to build the chart for.

        Returns:
            The forecast every 15 minutes over the padded shoot window.

        Raises:
            PlanNotFound: No plan has this id.
            ForecastNotYetAvailable: The last day of the chart range is more
                than `MAX_FORECAST_DAYS_AHEAD` days after today.
            ChartUnavailable: The plan has no approved location or schedule,
                or Open-Meteo did not return a usable forecast.
        """
        shoot_chart_window = load_shoot_chart_window(
            plan_service=self._plan_service,
            place_resolution_service=self._place_resolution_service,
            plan_id=plan_id,
        )
        timezone = ZoneInfo(shoot_chart_window.timezone_name)
        today = self._clock().astimezone(timezone).date()
        last_forecast_date = today + timedelta(days=MAX_FORECAST_DAYS_AHEAD)
        last_chart_date = shoot_chart_window.chart_end.date()
        if last_chart_date > last_forecast_date:
            raise ForecastNotYetAvailable(
                available_on=last_chart_date - timedelta(days=MAX_FORECAST_DAYS_AHEAD)
            )
        forecast_json, fetch_error = fetch_forecast_json(
            http_client=self._http_client,
            query_params=_forecast_query_for(shoot_chart_window=shoot_chart_window),
        )
        if fetch_error is not None:
            raise ChartUnavailable(detail=f"The forecast is not available: {fetch_error}.")
        return WeatherChart(
            timezone_name=shoot_chart_window.timezone_name,
            latitude=shoot_chart_window.latitude,
            longitude=shoot_chart_window.longitude,
            shoot_window_start=shoot_chart_window.shoot_window_start,
            shoot_window_end=shoot_chart_window.shoot_window_end,
            chart_start=shoot_chart_window.chart_start,
            chart_end=shoot_chart_window.chart_end,
            points=build_weather_points(
                forecast_json=forecast_json,
                timezone=timezone,
                chart_start=shoot_chart_window.chart_start,
                chart_end=shoot_chart_window.chart_end,
            ),
        )


def _forecast_query_for(*, shoot_chart_window: ShootChartWindow) -> dict:
    """Build the Open-Meteo query for the chart range, in the shoot city's timezone.

    Args:
        shoot_chart_window: The place and padded range to fetch.

    Returns:
        The query parameters. Units are left at Open-Meteo's defaults.
    """
    return {
        "latitude": shoot_chart_window.latitude,
        "longitude": shoot_chart_window.longitude,
        "minutely_15": ",".join(MINUTELY_VARIABLES),
        "hourly": ",".join(HOURLY_VARIABLES),
        "timezone": shoot_chart_window.timezone_name,
        "start_date": shoot_chart_window.chart_start.date().isoformat(),
        "end_date": shoot_chart_window.chart_end.date().isoformat(),
    }


def build_weather_points(
    *,
    forecast_json: dict,
    timezone: ZoneInfo,
    chart_start: datetime,
    chart_end: datetime,
) -> list[WeatherChartPoint]:
    """Turn Open-Meteo's response into one point per 15-minute slot on the chart.

    The slots run from the quarter hour at or before `chart_start` to the one at
    or after `chart_end`, so the curve covers the whole axis. Temperature, wind,
    visibility, and precipitation probability are read straight from the 15-minute rows. The cloud values
    are interpolated from the hourly rows.

    Args:
        forecast_json: The parsed Open-Meteo response.
        timezone: The shoot city's timezone, which Open-Meteo's times are in.
        chart_start: First moment on the chart.
        chart_end: Last moment on the chart.

    Returns:
        The points, oldest first.

    Raises:
        ChartUnavailable: The response lacks the 15-minute or hourly rows, or
            their columns have different lengths, or no slot is in range.
    """
    minutely_times, minutely_columns = _read_rows(
        forecast_json=forecast_json,
        section="minutely_15",
        variables=MINUTELY_VARIABLES,
        timezone=timezone,
    )
    hourly_times, hourly_columns = _read_rows(
        forecast_json=forecast_json,
        section="hourly",
        variables=HOURLY_VARIABLES,
        timezone=timezone,
    )
    first_slot = _round_down_to_slot(moment=chart_start)
    last_slot = _round_down_to_slot(moment=chart_end)
    if last_slot < chart_end:
        last_slot += timedelta(minutes=SLOT_MINUTES)
    points: list[WeatherChartPoint] = []
    for row_index, slot_time in enumerate(minutely_times):
        if not first_slot <= slot_time <= last_slot:
            continue
        cloud_cover_by_variable = {
            hourly_variable: interpolate_hourly(
                hourly_times=hourly_times,
                hourly_values=hourly_columns[hourly_variable],
                moment=slot_time,
            )
            for hourly_variable in HOURLY_VARIABLES
        }
        points.append(
            WeatherChartPoint(
                time=slot_time,
                temperature_c=minutely_columns["temperature_2m"][row_index],
                cloud_cover_percent=cloud_cover_by_variable["cloud_cover"],
                cloud_cover_low_percent=cloud_cover_by_variable["cloud_cover_low"],
                cloud_cover_mid_percent=cloud_cover_by_variable["cloud_cover_mid"],
                cloud_cover_high_percent=cloud_cover_by_variable["cloud_cover_high"],
                wind_speed_kmh=minutely_columns["wind_speed_10m"][row_index],
                wind_direction_degrees=minutely_columns["wind_direction_10m"][row_index],
                wind_gusts_kmh=minutely_columns["wind_gusts_10m"][row_index],
                visibility_meters=minutely_columns["visibility"][row_index],
                precipitation_probability_percent=minutely_columns["precipitation_probability"][row_index],
            )
        )
    if not points:
        raise ChartUnavailable(detail="The forecast has no data for this time range.")
    return points


def _read_rows(
    *,
    forecast_json: dict,
    section: str,
    variables: tuple[str, ...],
    timezone: ZoneInfo,
) -> tuple[list[datetime], dict[str, list[float | None]]]:
    """Read one section of the response as aware times and one list per variable.

    Open-Meteo sends local times with no offset, so each is stamped with the
    shoot city's timezone.

    Args:
        forecast_json: The parsed Open-Meteo response.
        section: `minutely_15` or `hourly`.
        variables: The columns to read from that section.
        timezone: The timezone Open-Meteo's times are in.

    Returns:
        The row times and a column of values for each variable.

    Raises:
        ChartUnavailable: The section or a column is missing, or a column is
            not as long as the list of times.
    """
    rows = forecast_json.get(section) or {}
    time_strings = rows.get("time")
    if not time_strings:
        raise ChartUnavailable(detail=f"The forecast has no {section} data.")
    columns = {variable: rows.get(variable) for variable in variables}
    if any(column is None or len(column) != len(time_strings) for column in columns.values()):
        raise ChartUnavailable(detail=f"The forecast {section} columns do not match.")
    row_times = [
        datetime.fromisoformat(time_string).replace(tzinfo=timezone)
        for time_string in time_strings
    ]
    return row_times, columns  # type: ignore[return-value]


def _round_down_to_slot(*, moment: datetime) -> datetime:
    """Return the quarter hour at or before the moment."""
    return moment.replace(
        minute=moment.minute - moment.minute % SLOT_MINUTES, second=0, microsecond=0
    )


def interpolate_hourly(
    *,
    hourly_times: list[datetime],
    hourly_values: list[float | None],
    moment: datetime,
) -> float | None:
    """Estimate an hourly value at a moment by a straight line between two hours.

    Before the first hour or after the last, the nearest hour's value is used.
    If either hour beside the moment has no value, the answer is None, because
    guessing across a gap would show a number the provider never gave.

    Args:
        hourly_times: The hours the provider returned, oldest first.
        hourly_values: The value at each hour, or None where it was omitted.
        moment: The moment to estimate.

    Returns:
        The value rounded to one decimal place, or None when it is unknown.
    """
    next_index = bisect_right(a=hourly_times, x=moment)
    if next_index == 0:
        return hourly_values[0]
    if next_index == len(hourly_times):
        return hourly_values[-1]
    value_before = hourly_values[next_index - 1]
    value_after = hourly_values[next_index]
    if value_before is None or value_after is None:
        return None
    time_before = hourly_times[next_index - 1]
    hour_length = hourly_times[next_index] - time_before
    share_of_hour = (moment - time_before) / hour_length
    return round(value_before + (value_after - value_before) * share_of_hour, 1)
