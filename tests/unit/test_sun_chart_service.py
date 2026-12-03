"""Checks the sun chart: Astral's numbers for Miami, the window padding, and the 409 cases.

`SunChartService` loads a plan and a cached city, then asks Astral for the sun's
position and the day's events. The tests use fixed Miami coordinates and a fixed
date, so the expected golden hour and sunset are stable.
"""

from datetime import UTC, date, datetime, time
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.person_dependencies import person_id_from_header
from backend.api.plan_dependencies import plan_service_from_app
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.api.sun_chart_router import sun_chart_router, sun_chart_service_from_app
from backend.plan.shoot_chart_window import (
    CHART_PADDING_MINUTES,
    ChartUnavailable,
    ShootChartWindow,
    build_shoot_chart_window,
)
from backend.plan.shoot_window import ShootWindowTimes
from backend.plan.sun_chart_service import (
    SAMPLE_INTERVAL_MINUTES,
    SunChartService,
    build_shoot_day_from_window,
    build_sun_chart_from_window,
    shadow_length_ratio_for,
)
from backend.schemas.models import CachedLocality, Plan, ShootLocation, ShootSchedule
from tests.unit.plan_service_support import PERSON_ID, PLAN_ID, build_stored_plan

MIAMI_LATITUDE = 25.786
MIAMI_LONGITUDE = -80.186
MIAMI_TIMEZONE = "America/New_York"
SHOOT_DATE = date(year=2026, month=10, day=20)
LOCAL_ZONE = ZoneInfo(MIAMI_TIMEZONE)


def _miami_chart(*, window_start: time, window_end: time):
    """Build the chart for Miami on `SHOOT_DATE` with the given window."""
    return build_sun_chart_from_window(
        shoot_chart_window=build_shoot_chart_window(
            latitude=MIAMI_LATITUDE,
            longitude=MIAMI_LONGITUDE,
            timezone_name=MIAMI_TIMEZONE,
            shoot_date=SHOOT_DATE,
            shoot_window=ShootWindowTimes(start_local=window_start, end_local=window_end),
        )
    )


def test_chart_range_is_the_window_plus_padding_and_points_cover_it() -> None:
    """The chart starts an hour before the window and ends an hour after it."""
    chart = _miami_chart(window_start=time(hour=17, minute=15), window_end=time(hour=18, minute=45))

    assert chart.shoot_window_start == datetime(2026, 10, 20, 17, 15, tzinfo=LOCAL_ZONE)
    assert chart.chart_start == datetime(2026, 10, 20, 16, 15, tzinfo=LOCAL_ZONE)
    assert chart.chart_end == datetime(2026, 10, 20, 19, 45, tzinfo=LOCAL_ZONE)
    assert chart.points[0].time == chart.chart_start
    assert chart.points[-1].time == chart.chart_end
    first_gap_minutes = (chart.points[1].time - chart.points[0].time).total_seconds() / 60
    assert first_gap_minutes == SAMPLE_INTERVAL_MINUTES
    assert CHART_PADDING_MINUTES == 60


def test_sun_sets_through_the_evening_window() -> None:
    """Elevation falls, the azimuth is westerly, and the shadow ratio grows then disappears."""
    chart = _miami_chart(window_start=time(hour=17, minute=15), window_end=time(hour=18, minute=45))

    elevations = [point.elevation_degrees for point in chart.points]
    assert elevations == sorted(elevations, reverse=True)
    assert 200 < chart.points[0].azimuth_degrees < 290
    assert chart.points[0].shadow_length_ratio is not None
    assert chart.points[-1].elevation_degrees < 0
    assert chart.points[-1].shadow_length_ratio is None


def test_events_match_astral_and_flag_the_ones_in_the_window() -> None:
    """Evening golden hour, sunset, and blue hour appear; sunrise is off the chart."""
    chart = _miami_chart(window_start=time(hour=17, minute=15), window_end=time(hour=18, minute=45))

    events_by_kind = {event.kind: event for event in chart.events}
    assert set(events_by_kind) == {"evening_golden_hour", "sunset", "evening_blue_hour"}
    assert events_by_kind["evening_golden_hour"].overlaps_shoot_window is True
    assert events_by_kind["sunset"].end is None
    assert events_by_kind["evening_golden_hour"].start < events_by_kind["sunset"].start
    assert [event.start for event in chart.events] == sorted(event.start for event in chart.events)


def test_event_after_the_window_is_on_the_chart_but_not_flagged() -> None:
    """A window that ends before blue hour still shows blue hour if it is in the padding."""
    chart = _miami_chart(window_start=time(hour=16, minute=30), window_end=time(hour=18, minute=15))

    blue_hour_event = next(event for event in chart.events if event.kind == "evening_blue_hour")
    assert blue_hour_event.overlaps_shoot_window is False


def test_window_ending_before_it_starts_runs_into_the_next_day() -> None:
    """A 23:00 to 01:00 window ends on the next calendar day."""
    chart = _miami_chart(window_start=time(hour=23), window_end=time(hour=1))

    assert chart.shoot_window_end == datetime(2026, 10, 21, 1, 0, tzinfo=LOCAL_ZONE)


def test_shadow_ratio_is_one_at_forty_five_degrees_and_none_near_the_horizon() -> None:
    """A 45 degree sun gives a shadow as long as the object; a grazing sun gives no number."""
    assert shadow_length_ratio_for(elevation_degrees=45) == 1.0
    assert shadow_length_ratio_for(elevation_degrees=10) == 5.7
    assert shadow_length_ratio_for(elevation_degrees=0.2) is None
    assert shadow_length_ratio_for(elevation_degrees=-5) is None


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
            latitude=MIAMI_LATITUDE,
            longitude=MIAMI_LONGITUDE,
            timezone_name=MIAMI_TIMEZONE,
        )


def _service_for(*, plan: Plan) -> SunChartService:
    """Build the service over fakes that return `plan` and the Miami city."""
    return SunChartService(
        plan_service=_FakePlanService(plan=plan),  # type: ignore[arg-type]
        place_resolution_service=_FakePlaceResolution(),  # type: ignore[arg-type]
    )


def _plan_with_approved_location(**plan_fields: object) -> Plan:
    """Build a plan with a confirmed schedule and an approved location."""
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
            latitude=MIAMI_LATITUDE,
            longitude=MIAMI_LONGITUDE,
            created_at=created_at,
        ),
        "shoot_schedule": ShootSchedule(
            subject="architecture",
            locality="Miami",
            shoot_date=SHOOT_DATE,
            window_start_local=time(hour=17, minute=15),
            window_end_local=time(hour=18, minute=45),
        ),
    }
    return build_stored_plan(**{**default_plan_fields, **plan_fields})


def test_service_builds_a_chart_for_an_approved_location() -> None:
    """A plan with an approved location and a full window gets a chart in the city timezone."""
    sun_chart = _service_for(plan=_plan_with_approved_location()).build_sun_chart(plan_id=PLAN_ID)

    assert sun_chart.timezone_name == MIAMI_TIMEZONE
    assert sun_chart.latitude == MIAMI_LATITUDE
    assert len(sun_chart.points) > 30


def test_service_refuses_a_plan_without_an_approved_location() -> None:
    """No approved location means no chart, with a reason the screen can show."""
    plan = _plan_with_approved_location(shoot_location=None, location_approved_at=None)

    with pytest.raises(ChartUnavailable) as raised:
        _service_for(plan=plan).build_sun_chart(plan_id=PLAN_ID)

    assert "Approve a location" in raised.value.detail


def test_service_refuses_a_schedule_without_a_time_window() -> None:
    """A schedule with no end time cannot draw a shoot window."""
    schedule_without_end = ShootSchedule(
        subject="architecture",
        locality="Miami",
        shoot_date=SHOOT_DATE,
        window_start_local=time(hour=17),
    )
    plan = _plan_with_approved_location(shoot_schedule=schedule_without_end)

    with pytest.raises(ChartUnavailable):
        _service_for(plan=plan).build_sun_chart(plan_id=PLAN_ID)


def test_service_refuses_a_plan_whose_city_is_not_stored() -> None:
    """A city id with no cached row cannot give a timezone."""
    plan = _plan_with_approved_location(locality_id="gone")

    with pytest.raises(ChartUnavailable):
        _service_for(plan=plan).build_sun_chart(plan_id=PLAN_ID)


class _OwningPlanService:
    """Stand-in for `PlanService` that says every caller owns every plan."""

    def assert_plan_owned_by(self, *, plan_id: UUID, person_id: UUID) -> None:
        """Accept every plan so the route under test is the one that answers."""


def _client_for(*, plan: Plan) -> TestClient:
    """Build an app with the sun chart route over a service that returns `plan`."""
    app = FastAPI()
    register_plan_error_handlers(app)
    app.include_router(router=sun_chart_router, prefix="/api")
    app.dependency_overrides[plan_service_from_app] = _OwningPlanService
    app.dependency_overrides[sun_chart_service_from_app] = lambda: _service_for(plan=plan)
    app.dependency_overrides[person_id_from_header] = lambda: PERSON_ID
    return TestClient(app)


def test_route_returns_the_chart_as_json() -> None:
    """The route answers 200 with the points and events the browser draws."""
    response = _client_for(plan=_plan_with_approved_location()).get(
        f"/api/plans/{PLAN_ID}/sun-chart"
    )

    assert response.status_code == 200
    body = response.json()
    assert body["timezone_name"] == MIAMI_TIMEZONE
    assert body["points"][0]["elevation_degrees"] > 0
    assert {event["kind"] for event in body["events"]} >= {"evening_golden_hour", "sunset"}


def test_route_answers_409_with_the_reason_when_no_location_is_approved() -> None:
    """The placeholder stays up because the route says why there is no chart."""
    plan = _plan_with_approved_location(shoot_location=None, location_approved_at=None)

    response = _client_for(plan=plan).get(f"/api/plans/{PLAN_ID}/sun-chart")

    assert response.status_code == 409
    assert "Approve a location" in response.json()["detail"]


def test_the_shoot_day_lists_every_event_of_the_date_even_ones_far_from_the_window() -> None:
    """An evening window still gets the morning events, so a morning-light shot has a place."""
    shoot_day = _service_for(plan=_plan_with_approved_location()).build_shoot_day(plan_id=PLAN_ID)

    event_kinds = {event.kind for event in shoot_day.events}
    assert event_kinds == {
        "sunrise",
        "morning_golden_hour",
        "morning_blue_hour",
        "evening_golden_hour",
        "sunset",
        "evening_blue_hour",
    }
    assert [event.start for event in shoot_day.events] == sorted(
        event.start for event in shoot_day.events
    )
    assert shoot_day.shoot_date == SHOOT_DATE
    assert shoot_day.timezone_name == MIAMI_TIMEZONE
    assert shoot_day.shoot_window_start == datetime(
        year=2026, month=10, day=20, hour=17, minute=15, tzinfo=LOCAL_ZONE
    )


def _reykjavik_midsummer_window() -> ShootChartWindow:
    """Build Reykjavik's window of 22:00 to 01:00 on 21 June 2027."""
    return build_shoot_chart_window(
        latitude=64.1466,
        longitude=-21.9426,
        timezone_name="Atlantic/Reykjavik",
        shoot_date=date(year=2027, month=6, day=21),
        shoot_window=ShootWindowTimes(start_local=time(hour=22), end_local=time(hour=1)),
    )


def test_the_sunset_inside_a_window_past_midnight_is_on_the_chart_and_the_shoot_day() -> None:
    """Reykjavik's window of 22:00 to 01:00 contains the 00:02 sunset of 22 June.

    Both the chart's Key times and the Day tab must list it, marked as inside
    the window, or the person sees an empty list for a night with a sunset.
    """
    window = _reykjavik_midsummer_window()
    chart = build_sun_chart_from_window(shoot_chart_window=window)
    shoot_day = build_shoot_day_from_window(shoot_chart_window=window)

    chart_sunsets_in_window = [
        event for event in chart.events if event.kind == "sunset" and event.overlaps_shoot_window
    ]
    assert [event.start.strftime("%d %H:%M") for event in chart_sunsets_in_window] == ["22 00:02"]
    day_sunset_starts = [
        event.start.strftime("%d %H:%M") for event in shoot_day.events if event.kind == "sunset"
    ]
    assert "22 00:02" in day_sunset_starts


def test_the_shoot_day_leaves_out_the_next_mornings_events_for_an_evening_window() -> None:
    """The 22 June sunrise at 02:56 is after the window ends at 01:00, so the Day tab skips it."""
    shoot_day = build_shoot_day_from_window(shoot_chart_window=_reykjavik_midsummer_window())

    sunrise_dates = [event.start.date() for event in shoot_day.events if event.kind == "sunrise"]
    assert sunrise_dates == [date(year=2027, month=6, day=21)]


def test_the_chart_and_shoot_day_carry_the_reason_for_a_missing_event() -> None:
    """Reykjavik at midsummer has no golden or blue hour, and both answers say why."""
    window = _reykjavik_midsummer_window()
    chart = build_sun_chart_from_window(shoot_chart_window=window)
    shoot_day = build_shoot_day_from_window(shoot_chart_window=window)

    for missing_events in (chart.missing_events, shoot_day.missing_events):
        assert {missing_event.kind for missing_event in missing_events} == {
            "morning_golden_hour",
            "evening_golden_hour",
            "morning_blue_hour",
            "evening_blue_hour",
        }
        assert all("on this date" in missing_event.reason for missing_event in missing_events)


def test_the_shoot_day_route_refuses_a_plan_without_an_approved_location() -> None:
    """The Day tab keeps its message because the route says why there is no strip."""
    plan = _plan_with_approved_location(shoot_location=None, location_approved_at=None)

    response = _client_for(plan=plan).get(f"/api/plans/{PLAN_ID}/shoot-day")

    assert response.status_code == 409
    assert "Approve a location" in response.json()["detail"]


def test_the_shoot_day_route_returns_the_events_as_json() -> None:
    """The route answers 200 with the date, the window, and the events the strip draws."""
    response = _client_for(plan=_plan_with_approved_location()).get(
        f"/api/plans/{PLAN_ID}/shoot-day"
    )

    assert response.status_code == 200
    body = response.json()
    assert body["shoot_date"] == "2026-10-20"
    assert {event["kind"] for event in body["events"]} >= {"morning_blue_hour", "evening_blue_hour"}
