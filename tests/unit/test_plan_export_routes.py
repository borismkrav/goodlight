"""Checks the PDF export route through FastAPI, and the print page address it opens.

A fake `PlanPdfExportService` stands in for the real one, so the tests run the
real route, query validation, ownership check, and error mapping without
starting Chromium. A wrong rule here would let one person print another
person's plan, start a browser for a request with no tabs, or answer 500 when
Chromium is missing instead of saying how to install it.
"""

from typing import cast
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.person_dependencies import person_id_from_header
from backend.api.plan_dependencies import plan_service_from_app
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.api.plan_export_router import (
    plan_export_router,
    plan_pdf_export_service_from_app,
)
from backend.plan.plan_pdf_export_service import (
    PdfRendererUnavailable,
    PlanPdfExportService,
    PlanPrintPageFailed,
    PlanPrintPageTimedOut,
    build_plan_print_page_url,
    build_selected_person_script,
)
from backend.plan.plan_service import PlanService
from backend.schemas.plan_export_models import (
    PlanPdfExportOptions,
    PlanPdfViewerSettings,
)
from tests.unit.plan_service_fake import OwnedPlanService

PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b1")
PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a1")
OTHER_PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a2")
FAKE_PDF_BYTES = b"%PDF-1.7 fake"


class FakePlanPdfExportService:
    """Records each export it is asked for and returns fixed bytes or a set error.

    Attributes:
        requested_exports: The plan id, person id, and options of every call.
        requested_viewer_settings: The browser language and time zone of every call.
        error_to_raise: An exception to raise instead of returning bytes.
    """

    def __init__(self) -> None:
        """Start with no recorded exports and no error."""
        self.requested_exports: list[tuple[UUID, UUID, PlanPdfExportOptions]] = []
        self.requested_viewer_settings: list[PlanPdfViewerSettings] = []
        self.error_to_raise: Exception | None = None

    async def render_plan_pdf(
        self,
        *,
        plan_id: UUID,
        person_id: UUID,
        plan_pdf_export_options: PlanPdfExportOptions,
        plan_pdf_viewer_settings: PlanPdfViewerSettings,
    ) -> bytes:
        """Record the call, then raise the set error or return the fake PDF."""
        self.requested_exports.append((plan_id, person_id, plan_pdf_export_options))
        self.requested_viewer_settings.append(plan_pdf_viewer_settings)
        if self.error_to_raise is not None:
            raise self.error_to_raise
        return FAKE_PDF_BYTES


@pytest.fixture
def fake_export_service() -> FakePlanPdfExportService:
    """Return a fresh fake export service for one test."""
    return FakePlanPdfExportService()


@pytest.fixture
def client(fake_export_service: FakePlanPdfExportService) -> TestClient:
    """Return a test client whose app owns `PLAN_ID` for `PERSON_ID`."""
    app = FastAPI()
    app.include_router(router=plan_export_router)
    register_plan_error_handlers(app)
    app.dependency_overrides[plan_pdf_export_service_from_app] = lambda: cast(
        PlanPdfExportService, fake_export_service
    )
    app.dependency_overrides[plan_service_from_app] = lambda: cast(
        PlanService, OwnedPlanService(owned_plan_id=PLAN_ID)
    )
    app.dependency_overrides[person_id_from_header] = lambda: PERSON_ID
    return TestClient(app=app)


def test_export_returns_the_pdf_for_the_chosen_tabs_and_colors(
    client: TestClient, fake_export_service: FakePlanPdfExportService
) -> None:
    """The route passes every chosen tab and the colors to the service, and sends a PDF."""
    response = client.get(
        url=f"/plans/{PLAN_ID}/export/pdf",
        params={
            "sections": ["shots", "kit"],
            "color_scheme": "dark",
            "uses_custom_colors": "true",
            "moodboard_grouping": "folders",
            "timeline_format": "both",
        },
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content == FAKE_PDF_BYTES
    assert fake_export_service.requested_exports == [
        (
            PLAN_ID,
            PERSON_ID,
            PlanPdfExportOptions(
                sections=["shots", "kit"],
                color_scheme="dark",
                uses_custom_colors=True,
                moodboard_grouping="folders",
                timeline_format="both",
            ),
        )
    ]


def test_export_defaults_to_light_built_in_colors(
    client: TestClient, fake_export_service: FakePlanPdfExportService
) -> None:
    """A request that names only the tabs prints in the light theme with the app's colors."""
    response = client.get(
        url=f"/plans/{PLAN_ID}/export/pdf", params={"sections": ["notes"]}
    )

    assert response.status_code == 200
    exported_options = fake_export_service.requested_exports[0][2]
    assert exported_options.color_scheme == "light"
    assert exported_options.uses_custom_colors is False
    assert exported_options.moodboard_grouping == "flat"
    assert exported_options.timeline_format == "list"


def test_export_refuses_an_unknown_timeline_format(
    client: TestClient, fake_export_service: FakePlanPdfExportService
) -> None:
    """A timeline format other than list, gantt or both is refused with 422."""
    response = client.get(
        url=f"/plans/{PLAN_ID}/export/pdf",
        params={"sections": ["day"], "timeline_format": "poster"},
    )

    assert response.status_code == 422
    assert fake_export_service.requested_exports == []


def test_export_without_a_tab_is_refused_before_a_browser_starts(
    client: TestClient, fake_export_service: FakePlanPdfExportService
) -> None:
    """A PDF with only a cover page is refused with 422."""
    response = client.get(url=f"/plans/{PLAN_ID}/export/pdf")

    assert response.status_code == 422
    assert fake_export_service.requested_exports == []


def test_export_refuses_an_unknown_tab(
    client: TestClient, fake_export_service: FakePlanPdfExportService
) -> None:
    """Overview is the cover page, so it is not a tab the request may name."""
    response = client.get(
        url=f"/plans/{PLAN_ID}/export/pdf", params={"sections": ["overview"]}
    )

    assert response.status_code == 422
    assert fake_export_service.requested_exports == []


def test_export_of_a_plan_the_person_does_not_own_is_404(
    client: TestClient, fake_export_service: FakePlanPdfExportService
) -> None:
    """Another person's plan is reported as missing and never printed."""
    response = client.get(
        url=f"/plans/{OTHER_PLAN_ID}/export/pdf", params={"sections": ["shots"]}
    )

    assert response.status_code == 404
    assert fake_export_service.requested_exports == []


@pytest.mark.parametrize(
    argnames=("export_error", "expected_status_code"),
    argvalues=[
        (PdfRendererUnavailable("Install Chromium."), 503),
        (PlanPrintPageFailed("The shot list could not be loaded."), 502),
        (PlanPrintPageTimedOut("Try again."), 504),
    ],
)
def test_export_failures_answer_with_their_status_and_sentence(
    client: TestClient,
    fake_export_service: FakePlanPdfExportService,
    export_error: Exception,
    expected_status_code: int,
) -> None:
    """Each export failure keeps its own status code and the sentence the person reads."""
    fake_export_service.error_to_raise = export_error

    response = client.get(
        url=f"/plans/{PLAN_ID}/export/pdf", params={"sections": ["shots"]}
    )

    assert response.status_code == expected_status_code
    assert response.json() == {"detail": str(export_error)}


def test_print_page_url_lists_each_tab_and_the_colors() -> None:
    """The print page reads one `sections` parameter per tab, in the names `planPrintOptions.ts` uses."""
    print_page_url = build_plan_print_page_url(
        frontend_base_url="http://localhost:5173",
        plan_id=PLAN_ID,
        plan_pdf_export_options=PlanPdfExportOptions(
            sections=["day", "moodboard"],
            color_scheme="dark",
            uses_custom_colors=True,
            moodboard_grouping="flat",
            timeline_format="gantt",
        ),
    )

    assert print_page_url == (
        f"http://localhost:5173/print/plans/{PLAN_ID}"
        "?sections=day&sections=moodboard&color_scheme=dark&uses_custom_colors=true"
        "&moodboard_grouping=flat&timeline_format=gantt"
    )


def test_export_accepts_the_people_tab(
    client: TestClient, fake_export_service: FakePlanPdfExportService
) -> None:
    """The People tab is printable, so the route accepts `people` and passes it to the service."""
    response = client.get(
        url=f"/plans/{PLAN_ID}/export/pdf", params={"sections": ["people", "notes"]}
    )

    assert response.status_code == 200
    requested_export = fake_export_service.requested_exports[0]
    assert requested_export[2].sections == ["people", "notes"]


def test_print_page_url_lists_the_people_tab() -> None:
    """The print page reads `sections=people`, the key the frontend's People tab uses."""
    print_page_url = build_plan_print_page_url(
        frontend_base_url="http://localhost:5173",
        plan_id=PLAN_ID,
        plan_pdf_export_options=PlanPdfExportOptions(sections=["people"]),
    )

    assert "sections=people" in print_page_url


def test_selected_person_script_stores_the_person_the_app_reads() -> None:
    """The script writes the `selectedPersonId` key that `apiClient.ts` sends as `X-Person-Id`."""
    selected_person_script = build_selected_person_script(person_id=PERSON_ID)

    assert selected_person_script == (
        f'window.localStorage.setItem("selectedPersonId", "{PERSON_ID}");'
    )


def test_export_passes_the_browser_language_and_time_zone_to_the_service(
    client: TestClient, fake_export_service: FakePlanPdfExportService
) -> None:
    """The `X-Client-Locale` and `X-Client-Timezone` headers reach the service, so Chromium prints the person's dates."""
    response = client.get(
        url=f"/plans/{PLAN_ID}/export/pdf",
        params={"sections": ["shots"]},
        headers={"X-Client-Locale": "ja-JP", "X-Client-Timezone": "Asia/Tokyo"},
    )

    assert response.status_code == 200
    assert fake_export_service.requested_viewer_settings == [
        PlanPdfViewerSettings(locale="ja-JP", time_zone_name="Asia/Tokyo")
    ]


def test_export_without_the_headers_keeps_the_server_defaults(
    client: TestClient, fake_export_service: FakePlanPdfExportService
) -> None:
    """A script that sends no headers still gets a PDF, printed in Chromium's own language and time zone."""
    response = client.get(
        url=f"/plans/{PLAN_ID}/export/pdf", params={"sections": ["shots"]}
    )

    assert response.status_code == 200
    assert fake_export_service.requested_viewer_settings == [PlanPdfViewerSettings()]


@pytest.mark.parametrize(
    argnames=("locale", "time_zone_name"),
    argvalues=[
        ("not a language", "Not/AZone"),
        ("en_US", "../etc/passwd"),
        ("", ""),
    ],
)
def test_viewer_settings_drop_values_chromium_would_refuse(
    locale: str, time_zone_name: str
) -> None:
    """A made-up language or time zone becomes None, so a bad header cannot fail the export."""
    viewer_settings = PlanPdfViewerSettings(
        locale=locale, time_zone_name=time_zone_name
    )

    assert viewer_settings.locale is None
    assert viewer_settings.time_zone_name is None


@pytest.mark.parametrize(
    argnames="locale",
    argvalues=["en", "ja-JP", "zh-Hant-TW", "ar-EG", "de-DE-u-nu-latn"],
)
def test_viewer_settings_keep_real_language_tags(locale: str) -> None:
    """Real browser language tags are kept as they are."""
    assert PlanPdfViewerSettings(locale=locale).locale == locale


def test_export_accepts_the_light_and_weather_tab(
    client: TestClient, fake_export_service: FakePlanPdfExportService
) -> None:
    """The Light & Weather tab is printable, so the route accepts `conditions` and passes it on."""
    response = client.get(
        url=f"/plans/{PLAN_ID}/export/pdf",
        params={"sections": ["day", "conditions"]},
    )

    assert response.status_code == 200
    requested_export = fake_export_service.requested_exports[0]
    assert requested_export[2].sections == ["day", "conditions"]


def test_print_page_url_lists_the_light_and_weather_tab() -> None:
    """The print page reads `sections=conditions`, the key the frontend's Light & Weather tab uses."""
    print_page_url = build_plan_print_page_url(
        frontend_base_url="http://localhost:5173",
        plan_id=PLAN_ID,
        plan_pdf_export_options=PlanPdfExportOptions(sections=["conditions"]),
    )

    assert "sections=conditions" in print_page_url
