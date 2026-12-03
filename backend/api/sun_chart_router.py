"""HTTP route for the sun chart of a plan.

`GET /api/plans/{plan_id}/sun-chart` returns the sun's position around the
shoot window, plus sunrise, sunset, golden hour, and blue hour.
`GET /api/plans/{plan_id}/shoot-day` returns every sun event of the whole shoot
date, which the Day tab draws on its strip. `main.py` stores
one `SunChartService` on the app. The route lives in its own module, apart from
`plan_router.py`, because it belongs to the sun chart feature and not to the
plan's session or schedule. It reuses `OwnedPlanId` so one person cannot read
another person's chart.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from backend.api.plan_dependencies import OwnedPlanId
from backend.plan.sun_chart_service import SunChartService
from backend.schemas.sun_chart_models import ShootDay, SunChart

sun_chart_router = APIRouter(prefix="/plans", tags=["Sun chart"])


def sun_chart_service_from_app(request: Request) -> SunChartService:
    """Return the `SunChartService` built when the process started.

    Args:
        request: The current HTTP request. Its app holds the service.

    Returns:
        The process-wide sun chart service.
    """
    return request.app.state.sun_chart_service


@sun_chart_router.get(path="/{plan_id}/sun-chart", response_model=SunChart)
def get_sun_chart(
    *,
    plan_id: OwnedPlanId,
    sun_chart_service: Annotated[
        SunChartService, Depends(dependency=sun_chart_service_from_app)
    ],
) -> SunChart:
    """Return the sun chart for the plan's approved location and shoot window.

    A plan with no approved location, or with no date or time window, is HTTP
    409 with the reason, so the screen can keep showing its placeholder.

    Args:
        plan_id: The plan the chart is for.
        sun_chart_service: The process-wide sun chart service.

    Returns:
        The sampled sun positions and the day's key events.
    """
    return sun_chart_service.build_sun_chart(plan_id=plan_id)


@sun_chart_router.get(path="/{plan_id}/shoot-day", response_model=ShootDay)
def get_shoot_day(
    *,
    plan_id: OwnedPlanId,
    sun_chart_service: Annotated[
        SunChartService, Depends(dependency=sun_chart_service_from_app)
    ],
) -> ShootDay:
    """Return every sun event of the shoot date, with the confirmed shoot window.

    A plan with no approved location, or with no date or time window, is HTTP
    409 with the reason, so the Day tab can say why it has no strip.

    Args:
        plan_id: The plan the day is for.
        sun_chart_service: The process-wide sun chart service.

    Returns:
        The date's sunrise, sunset, golden hours, and blue hours, and the window.
    """
    return sun_chart_service.build_shoot_day(plan_id=plan_id)
