"""Checks the weather chart: the 15-minute grid, cloud interpolation, and the 409 cases.

`WeatherChartService` loads a plan and a cached city, then asks Open-Meteo for the
forecast. The tests hand it an `httpx.Client` with a mock transport, so nothing
touches the network, and a fixed forecast, so the expected numbers are stable.
"""

from datetime import UTC, date, datetime, time, timedelta
from itertools import pairwise
from uuid import UUID
from zoneinfo import ZoneInfo

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.person_dependencies import person_id_from_header
from backend.api.plan_dependencies import plan_service_from_app
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.api.weather_chart_router import (
    weather_chart_router,
    weather_chart_service_from_app,
)
from backend.plan.shoot_chart_window import ChartUnavailable
from backend.plan.weather_chart_service import (
    ForecastNotYetAvailable,
    WeatherChartService,
    build_weather_points,
    interpolate_hourly,
)
from backend.schemas.models import CachedLocality, Plan, ShootLocation, ShootSchedule
from tests.unit.plan_service_support import PERSON_ID, PLAN_ID, build_stored_plan

MIAMI_TIMEZONE = "America/New_York"
LOCAL_ZONE = ZoneInfo(MIAMI_TIMEZONE)
TODAY = datetime.now(LOCAL_ZONE).date()


def _local(*, day: date, hour: int, minute: int = 0) -> datetime:
    """Build a Miami time on `day`."""
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=LOCAL_ZONE)


def _forecast_json_for(*, day: date) -> dict:
    """Build a one-day Open-Meteo response with predictable numbers.

    Temperature is the hour of the day. Cloud cover is ten times the hour, so
    17:00 is 170 and 18:00 is 180, which makes an interpolated value easy to check.
    """
    quarter_hours = [
        datetime(day.year, day.month, day.day, hour, minute)
        for hour in range(24)
        for minute in (0, 15, 30, 45)
    ]
    hours = [datetime(day.year, day.month, day.day, hour) for hour in range(24)]
    return {
        "minutely_15": {
            "time": [moment.isoformat(timespec="minutes") for moment in quarter_hours],
            "temperature_2m": [float(moment.hour) for moment in quarter_hours],
            "wind_speed_10m": [5.0] * len(quarter_hours),
            "wind_direction_10m": [270.0] * len(quarter_hours),
            "wind_gusts_10m": [9.0] * len(quarter_hours),
            "visibility": [24000.0] * len(quarter_hours),
            "precipitation_probability": [float(moment.minute) for moment in quarter_hours],
        },
        "hourly": {
            "time": [moment.isoformat(timespec="minutes") for moment in hours],
            "cloud_cover": [float(moment.hour * 10) for moment in hours],
            "cloud_cover_low": [0.0] * len(hours),
            "cloud_cover_mid": [0.0] * len(hours),
            "cloud_cover_high": [float(moment.hour * 10) for moment in hours],
        },
    }


def test_interpolation_is_a_straight_line_between_two_hours() -> None:
    """Halfway between a 40 and a 60 is 50, and a quarter of the way is 45."""
    hour_one = _local(day=TODAY, hour=1)
    hour_two = _local(day=TODAY, hour=2)

    halfway = interpolate_hourly(
        hourly_times=[hour_one, hour_two],
        hourly_values=[40.0, 60.0],
        moment=_local(day=TODAY, hour=1, minute=30),
    )
    quarter = interpolate_hourly(
        hourly_times=[hour_one, hour_two],
        hourly_values=[40.0, 60.0],
        moment=_local(day=TODAY, hour=1, minute=15),
    )

    assert halfway == 50.0
    assert quarter == 45.0


def test_interpolation_uses_the_nearest_hour_outside_the_range_and_none_across_a_gap() -> None:
    """The edges repeat the end value, and a missing hour is never guessed across."""
    hour_one = _local(day=TODAY, hour=1)
    hour_two = _local(day=TODAY, hour=2)

    assert interpolate_hourly(
        hourly_times=[hour_one, hour_two],
        hourly_values=[40.0, 60.0],
        moment=_local(day=TODAY, hour=0, minute=30),
    ) == 40.0
    assert interpolate_hourly(
        hourly_times=[hour_one, hour_two],
        hourly_values=[40.0, 60.0],
        moment=_local(day=TODAY, hour=3),
    ) == 60.0
    assert interpolate_hourly(
        hourly_times=[hour_one, hour_two],
        hourly_values=[40.0, None],
        moment=_local(day=TODAY, hour=1, minute=30),
    ) is None


def test_points_cover_the_chart_range_every_fifteen_minutes() -> None:
    """A range that is not on a quarter hour is widened to the quarter hours around it."""
    points = build_weather_points(
        forecast_json=_forecast_json_for(day=TODAY),
        timezone=LOCAL_ZONE,
        chart_start=_local(day=TODAY, hour=16, minute=10),
        chart_end=_local(day=TODAY, hour=19, minute=50),
    )

    assert points[0].time == _local(day=TODAY, hour=16)
    assert points[-1].time == _local(day=TODAY, hour=20)
    gaps = {(second.time - first.time) for first, second in pairwise(points)}
    assert gaps == {timedelta(minutes=15)}


def test_cloud_is_interpolated_while_temperature_wind_and_visibility_are_read_as_given() -> None:
    """At 17:30 the cloud is halfway between 17:00 and 18:00, and the rest is the 15-minute row."""
    points = build_weather_points(
        forecast_json=_forecast_json_for(day=TODAY),
        timezone=LOCAL_ZONE,
        chart_start=_local(day=TODAY, hour=17),
        chart_end=_local(day=TODAY, hour=18),
    )

    half_past_five = next(point for point in points if point.time == _local(day=TODAY, hour=17, minute=30))
    assert half_past_five.cloud_cover_percent == 175.0
    assert half_past_five.cloud_cover_high_percent == 175.0
    assert half_past_five.temperature_c == 17.0
    assert half_past_five.wind_direction_degrees == 270.0
    assert half_past_five.visibility_meters == 24000.0
    assert half_past_five.precipitation_probability_percent == 30.0


def test_a_response_without_fifteen_minute_rows_is_refused() -> None:
    """A forecast that lacks the 15-minute section cannot draw the chart."""
    forecast_json = _forecast_json_for(day=TODAY)
    del forecast_json["minutely_15"]

    with pytest.raises(ChartUnavailable):
        build_weather_points(
            forecast_json=forecast_json,
            timezone=LOCAL_ZONE,
            chart_start=_local(day=TODAY, hour=17),
            chart_end=_local(day=TODAY, hour=18),
        )


class _FakePlanService:
    """Stand-in for `PlanService` that returns one stored plan."""

    def __init__(self, *, plan: Plan) -> None:
        """Keep the plan to return."""
        self._plan = plan

    def get_plan(self, *, plan_id: UUID) -> Plan:
        """Return the plan whatever the id."""
        return self._plan


class _FakePlaceResolution:
    """Stand-in for `PlaceResolutionService` that knows one Miami city."""

    def get_locality(self, *, locality_id: str) -> CachedLocality | None:
        """Return Miami for `miami`, otherwise nothing."""
        if locality_id != "miami":
            return None
        return CachedLocality(
            locality_id="miami",
            locality="Miami",
            country="United States",
            country_code="US",
            provider="nominatim",
            retrieved_at=datetime(year=2026, month=1, day=1, tzinfo=UTC),
            latitude=25.786,
            longitude=-80.186,
            timezone_name=MIAMI_TIMEZONE,
        )


def _plan_on(*, shoot_date: date, **plan_fields: object) -> Plan:
    """Build a plan with an approved location and a 17:15 to 18:45 shoot on `shoot_date`."""
    created_at = datetime(2026, 10, 1, tzinfo=UTC)
    default_plan_fields: dict[str, object] = {
        "plan_status": "approved",
        "shoot_schedule_status": "confirmed",
        "locality_id": "miami",
        "location_approved_at": created_at,
        "shoot_location": ShootLocation(
            shoot_location_id=UUID(int=1),
            plan_id=PLAN_ID,
            poi_id="poi-perez",
            location_name="Perez Art Museum",
            latitude=25.786,
            longitude=-80.186,
            created_at=created_at,
        ),
        "shoot_schedule": ShootSchedule(
            subject="architecture",
            locality="Miami",
            shoot_date=shoot_date,
            window_start_local=time(hour=17, minute=15),
            window_end_local=time(hour=18, minute=45),
        ),
    }
    return build_stored_plan(**{**default_plan_fields, **plan_fields})


class _RecordedRequests:
    """Remembers the query of each request the mock provider receives."""

    def __init__(self) -> None:
        """Start with no requests."""
        self.queries: list[dict[str, str]] = []


def _service_for(
    *, plan: Plan, forecast_json: dict | None = None, status_code: int = 200
) -> tuple[WeatherChartService, _RecordedRequests]:
    """Build the service over fakes, with a provider that answers `forecast_json`."""
    recorded_requests = _RecordedRequests()

    def answer(request: httpx.Request) -> httpx.Response:
        recorded_requests.queries.append(dict(request.url.params))
        return httpx.Response(status_code=status_code, json=forecast_json or {})

    service = WeatherChartService(
        plan_service=_FakePlanService(plan=plan),  # type: ignore[arg-type]
        place_resolution_service=_FakePlaceResolution(),  # type: ignore[arg-type]
        http_client=httpx.Client(transport=httpx.MockTransport(answer)),
    )
    return service, recorded_requests


def test_service_asks_for_the_padded_range_and_returns_points_on_the_sun_charts_axis() -> None:
    """The query covers the shoot day, and the chart range is the window plus an hour each side."""
    shoot_date = TODAY + timedelta(days=3)
    service, recorded_requests = _service_for(
        plan=_plan_on(shoot_date=shoot_date),
        forecast_json=_forecast_json_for(day=shoot_date),
    )

    weather_chart = service.build_weather_chart(plan_id=PLAN_ID)

    query = recorded_requests.queries[0]
    assert query["start_date"] == shoot_date.isoformat()
    assert query["timezone"] == MIAMI_TIMEZONE
    assert "visibility" in query["minutely_15"]
    assert "precipitation_probability" in query["minutely_15"]
    assert "cloud_cover_high" in query["hourly"]
    assert weather_chart.chart_start == _local(day=shoot_date, hour=16, minute=15)
    assert weather_chart.chart_end == _local(day=shoot_date, hour=19, minute=45)
    assert weather_chart.points[0].time == _local(day=shoot_date, hour=16, minute=15)
    assert weather_chart.points[-1].time == _local(day=shoot_date, hour=19, minute=45)


def test_service_says_when_the_forecast_opens_for_a_shoot_that_is_too_far_away() -> None:
    """A shoot 40 days out is refused with the date it comes within 15 days."""
    shoot_date = TODAY + timedelta(days=40)
    service, recorded_requests = _service_for(plan=_plan_on(shoot_date=shoot_date))

    with pytest.raises(ForecastNotYetAvailable) as raised:
        service.build_weather_chart(plan_id=PLAN_ID)

    assert raised.value.available_on == shoot_date - timedelta(days=15)
    assert recorded_requests.queries == []


def test_service_refuses_a_shoot_one_day_past_the_last_forecast_date() -> None:
    """A shoot 16 days out is refused before the request, since Open-Meteo would answer 400.

    Open-Meteo's 16 forecast days count today, so its last date is today plus 15.
    """
    shoot_date = TODAY + timedelta(days=16)
    service, recorded_requests = _service_for(plan=_plan_on(shoot_date=shoot_date))

    with pytest.raises(ForecastNotYetAvailable) as raised:
        service.build_weather_chart(plan_id=PLAN_ID)

    assert raised.value.available_on == TODAY + timedelta(days=1)
    assert recorded_requests.queries == []


def test_service_fetches_a_shoot_on_the_last_forecast_date() -> None:
    """A shoot 15 days out is the furthest Open-Meteo accepts, so it is fetched."""
    shoot_date = TODAY + timedelta(days=15)
    service, recorded_requests = _service_for(
        plan=_plan_on(shoot_date=shoot_date),
        forecast_json=_forecast_json_for(day=shoot_date),
    )

    service.build_weather_chart(plan_id=PLAN_ID)

    assert recorded_requests.queries[0]["end_date"] == shoot_date.isoformat()


def test_service_refuses_a_plan_without_an_approved_location() -> None:
    """No approved location means no chart, and no request goes to the provider."""
    plan = _plan_on(
        shoot_date=TODAY + timedelta(days=3), shoot_location=None, location_approved_at=None
    )
    service, recorded_requests = _service_for(plan=plan)

    with pytest.raises(ChartUnavailable) as raised:
        service.build_weather_chart(plan_id=PLAN_ID)

    assert "Approve a location" in raised.value.detail
    assert recorded_requests.queries == []


def test_service_turns_a_provider_error_into_a_chart_unavailable_reason() -> None:
    """A 400 from Open-Meteo is not retried and reaches the screen as a reason."""
    service, recorded_requests = _service_for(
        plan=_plan_on(shoot_date=TODAY + timedelta(days=3)), status_code=400
    )

    with pytest.raises(ChartUnavailable) as raised:
        service.build_weather_chart(plan_id=PLAN_ID)

    assert "provider status 400" in raised.value.detail
    assert len(recorded_requests.queries) == 1


class _OwningPlanService:
    """Stand-in for `PlanService` that says every caller owns every plan."""

    def assert_plan_owned_by(self, *, plan_id: UUID, person_id: UUID) -> None:
        """Accept every plan so the route under test is the one that answers."""


def _client_for(*, service: WeatherChartService) -> TestClient:
    """Build an app with the weather chart route over `service`."""
    app = FastAPI()
    register_plan_error_handlers(app)
    app.include_router(router=weather_chart_router, prefix="/api")
    app.dependency_overrides[plan_service_from_app] = _OwningPlanService
    app.dependency_overrides[weather_chart_service_from_app] = lambda: service
    app.dependency_overrides[person_id_from_header] = lambda: PERSON_ID
    return TestClient(app)


def test_route_returns_the_chart_as_json() -> None:
    """The route answers 200 with the points the browser draws."""
    shoot_date = TODAY + timedelta(days=3)
    service, _ = _service_for(
        plan=_plan_on(shoot_date=shoot_date),
        forecast_json=_forecast_json_for(day=shoot_date),
    )

    response = _client_for(service=service).get(f"/api/plans/{PLAN_ID}/weather-chart")

    assert response.status_code == 200
    body = response.json()
    assert body["timezone_name"] == MIAMI_TIMEZONE
    assert body["points"][0]["wind_speed_kmh"] == 5.0


def test_route_answers_409_with_the_opening_date_for_a_far_away_shoot() -> None:
    """The screen gets the date the forecast opens, so it never repeats the 16-day rule."""
    shoot_date = TODAY + timedelta(days=40)
    service, _ = _service_for(plan=_plan_on(shoot_date=shoot_date))

    response = _client_for(service=service).get(f"/api/plans/{PLAN_ID}/weather-chart")

    assert response.status_code == 409
    assert response.json()["available_on"] == (shoot_date - timedelta(days=15)).isoformat()
