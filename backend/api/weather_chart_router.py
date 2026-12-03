"""HTTP route for the weather chart of a plan.

`GET /api/plans/{plan_id}/weather-chart` returns the forecast every 15 minutes
around the shoot window. `main.py` stores one `WeatherChartService` on the app.
The route lives in its own module, like `sun_chart_router.py`, because it belongs
to the weather chart feature and not to the plan's session or schedule. It reuses
`OwnedPlanId` so one person cannot read another person's chart.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from backend.api.plan_dependencies import OwnedPlanId
from backend.plan.weather_chart_service import WeatherChartService
from backend.schemas.weather_chart_models import WeatherChart

weather_chart_router = APIRouter(prefix="/plans", tags=["Weather chart"])


def weather_chart_service_from_app(request: Request) -> WeatherChartService:
    """Return the `WeatherChartService` built when the process started.

    Args:
        request: The current HTTP request. Its app holds the service.

    Returns:
        The process-wide weather chart service.
    """
    return request.app.state.weather_chart_service


@weather_chart_router.get(path="/{plan_id}/weather-chart", response_model=WeatherChart)
def get_weather_chart(
    *,
    plan_id: OwnedPlanId,
    weather_chart_service: Annotated[
        WeatherChartService, Depends(dependency=weather_chart_service_from_app)
    ],
) -> WeatherChart:
    """Return the forecast for the plan's approved location and shoot window.

    A plan with no approved location or no date and time window is HTTP 409
    with the reason. A shoot further away than the forecast reaches is also 409,
    and its body adds `available_on`, the date the forecast opens.

    Args:
        plan_id: The plan the chart is for.
        weather_chart_service: The process-wide weather chart service.

    Returns:
        The forecast every 15 minutes over the padded shoot window.
    """
    return weather_chart_service.build_weather_chart(plan_id=plan_id)
