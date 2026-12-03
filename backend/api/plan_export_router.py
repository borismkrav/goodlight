"""HTTP route that exports a plan as a PDF file.

The export dialog in the plan's options menu calls this route with the tabs
and the colors the person picked. `OwnedPlanId` checks that the person in
`X-Person-Id` owns the plan before a browser is started, so one person cannot
print another person's plan.

Unlike the other routes, this one is `async def`. Playwright's browser objects
belong to the event loop they were started on, and an `async def` route runs
on that loop, while a plain `def` route would run on a different worker thread
each time.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response

from backend.api.person_dependencies import PersonIdDependency
from backend.api.plan_dependencies import OwnedPlanId
from backend.plan.plan_pdf_export_service import PlanPdfExportService
from backend.schemas.plan_export_models import (
    PlanPdfExportOptions,
    PlanPdfViewerSettings,
)

plan_export_router = APIRouter(prefix="/plans/{plan_id}/export", tags=["Plan export"])


def plan_pdf_export_service_from_app(request: Request) -> PlanPdfExportService:
    """Return the `PlanPdfExportService` built when the process started.

    `main.py` stores that one instance on the app, so every export shares one
    Chromium instead of starting a browser per request.

    Args:
        request: The current HTTP request. Its app holds the service.

    Returns:
        The process-wide PDF export service.
    """
    return request.app.state.plan_pdf_export_service


def plan_pdf_viewer_settings_from_headers(
    *,
    x_client_locale: Annotated[str | None, Header()] = None,
    x_client_timezone: Annotated[str | None, Header()] = None,
) -> PlanPdfViewerSettings:
    """Read the browser's language and time zone from the request headers.

    The app's `apiClient.ts` sends `X-Client-Locale` (a language tag such as
    `ja-JP`) and `X-Client-Timezone` (an IANA name) on every request. A request
    without them, such as a script calling the API, gets no settings and the
    PDF keeps the server's own language and time zone.

    Args:
        x_client_locale: The `X-Client-Locale` header.
        x_client_timezone: The `X-Client-Timezone` header.

    Returns:
        The settings. A value that is not a real language tag or time zone is
        dropped by `PlanPdfViewerSettings`, so this never raises.
    """
    return PlanPdfViewerSettings(
        locale=x_client_locale, time_zone_name=x_client_timezone
    )


PlanPdfViewerSettingsDependency = Annotated[
    PlanPdfViewerSettings, Depends(dependency=plan_pdf_viewer_settings_from_headers)
]

PlanPdfExportServiceDependency = Annotated[
    PlanPdfExportService, Depends(dependency=plan_pdf_export_service_from_app)
]


@plan_export_router.get(
    path="/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def export_plan_pdf(
    *,
    plan_id: OwnedPlanId,
    person_id: PersonIdDependency,
    plan_pdf_export_options: Annotated[PlanPdfExportOptions, Query()],
    plan_pdf_viewer_settings: PlanPdfViewerSettingsDependency,
    plan_pdf_export_service: PlanPdfExportServiceDependency,
) -> Response:
    """Return the plan's cover page and chosen tabs as a PDF download.

    The query is `?sections=shots&sections=kit&color_scheme=light&uses_custom_colors=false`.
    FastAPI answers 422 when no section is named or a value is unknown. The
    `X-Client-Locale` and `X-Client-Timezone` headers set the language and time
    zone Chromium prints the dates in.

    Raises:
        PdfRendererUnavailable: Chromium or the print page cannot be reached
            (HTTP 503).
        PlanPrintPageFailed: The print page could not load the plan (HTTP 502).
        PlanPrintPageTimedOut: The print page did not finish in time (HTTP 504).
    """
    pdf_bytes = await plan_pdf_export_service.render_plan_pdf(
        plan_id=plan_id,
        person_id=person_id,
        plan_pdf_export_options=plan_pdf_export_options,
        plan_pdf_viewer_settings=plan_pdf_viewer_settings,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="plan-{plan_id}.pdf"'},
    )
