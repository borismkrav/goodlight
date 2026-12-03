"""Turn a plan into a PDF file by printing the frontend's print page in Chromium.

`PlanPdfExportService` opens the React print page (`/print/plans/<plan id>`)
in headless Chromium, which is a Chrome browser with no window, and saves that
page as a PDF. The PDF is drawn by the same components, theme tokens and fonts
as the app, so a shared file looks like the screen it came from, and the
layout of every tab lives in one place, the frontend.

The print page loads its data from the API as any page does, so the browser
must act for the person who asked. The app reads the person from the
`selectedPersonId` value in `localStorage`, and the service writes that value
into a fresh browser context, which is an isolated browser profile, before the
page runs. Each export gets its own context, so two people exporting at the
same time never see each other's plans. The same context takes the person's
browser language and time zone (`PlanPdfViewerSettings`), so a date on the
cover is the person's date and is written in the person's language.

Chromium takes about a second to start, so one browser is started on the first
export and reused until the app stops.
"""

import asyncio
import json
import logging
import os
from urllib.parse import urlencode
from uuid import UUID

from dotenv import load_dotenv
from playwright.async_api import Browser, Page, Playwright, async_playwright
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from backend.schemas.plan_export_models import (
    PlanPdfExportOptions,
    PlanPdfViewerSettings,
)

logger = logging.getLogger(name=__name__)

FRONTEND_BASE_URL_VARIABLE = "FRONTEND_BASE_URL"
DEFAULT_FRONTEND_BASE_URL = "http://localhost:5173"
SELECTED_PERSON_STORAGE_KEY = "selectedPersonId"
PRINT_PAGE_READY_TIMEOUT_MS = 90_000
PRINT_PAGE_FINISHED_SELECTOR = (
    '[data-print-state="ready"], [data-print-state="failed"]'
)
PRINT_PAGE_STATE_SELECTOR = "[data-print-state]"
LETTER_PAGE_VIEWPORT = {"width": 816, "height": 1056}


class PdfRendererUnavailable(Exception):
    """Chromium or the print page cannot be reached, so no PDF can be made.

    The message names the setup step that fixes it, such as installing
    Chromium or starting the frontend, because the person who sees it is the
    one running the app.
    """


class PlanPrintPageFailed(Exception):
    """The print page opened but could not load the plan's content.

    The message is the sentence the print page showed, such as an API error.
    """


class PlanPrintPageTimedOut(Exception):
    """The print page did not finish loading the plan and its pictures in time."""


def build_frontend_base_url_from_env() -> str:
    """Read the address the React app is served from out of `FRONTEND_BASE_URL`.

    Chromium opens the print page at this address. FastAPI does not serve the
    React app, so the API cannot work the address out itself. When the
    variable is not set, the Vite dev server address that `make fe` starts is
    used, so local development needs no setting.

    Returns:
        The address with no trailing slash, such as `http://localhost:5173`.
    """
    load_dotenv()
    frontend_base_url = os.getenv(FRONTEND_BASE_URL_VARIABLE, "").strip()
    if not frontend_base_url:
        frontend_base_url = DEFAULT_FRONTEND_BASE_URL
    return frontend_base_url.rstrip("/")


def build_plan_print_page_url(
    *,
    frontend_base_url: str,
    plan_id: UUID,
    plan_pdf_export_options: PlanPdfExportOptions,
) -> str:
    """Build the address of the print page for one plan and one set of choices.

    The print page reads the same query parameter names (`sections`,
    `color_scheme`, `uses_custom_colors`, `moodboard_grouping`, `timeline_format`) in
    `planPrintOptions.ts`, so a change
    to a name must be made in both files. Each section is its own `sections`
    parameter, the form `URLSearchParams.getAll` reads.

    Args:
        frontend_base_url: Where the React app is served, with no trailing slash.
        plan_id: The plan to print.
        plan_pdf_export_options: The tabs and colors the person picked.

    Returns:
        The full address, such as
        `http://localhost:5173/print/plans/<id>?sections=shots&color_scheme=light&uses_custom_colors=false&moodboard_grouping=folders&timeline_format=list`.
    """
    query_parameters: list[tuple[str, str]] = []
    for section in plan_pdf_export_options.sections:
        query_parameters.append(("sections", section))
    query_parameters.append(("color_scheme", plan_pdf_export_options.color_scheme))
    uses_custom_colors_text = (
        "true" if plan_pdf_export_options.uses_custom_colors else "false"
    )
    query_parameters.append(("uses_custom_colors", uses_custom_colors_text))
    query_parameters.append(
        ("moodboard_grouping", plan_pdf_export_options.moodboard_grouping)
    )
    query_parameters.append(
        ("timeline_format", plan_pdf_export_options.timeline_format)
    )
    query_text = urlencode(query=query_parameters)
    return f"{frontend_base_url}/print/plans/{plan_id}?{query_text}"


def build_selected_person_script(*, person_id: UUID) -> str:
    """Build the script that tells the print page which person it acts for.

    The frontend's `apiClient.ts` sends the `selectedPersonId` value from
    `localStorage` as the `X-Person-Id` header on every request. Chromium runs
    this script before any script of the page, so the print page's first API
    call already carries the person. `json.dumps` writes each value as a
    JavaScript string, so nothing in it can end the string early.

    Args:
        person_id: The person who asked for the export.

    Returns:
        One line of JavaScript.
    """
    storage_key_text = json.dumps(SELECTED_PERSON_STORAGE_KEY)
    person_id_text = json.dumps(str(person_id))
    return f"window.localStorage.setItem({storage_key_text}, {person_id_text});"


class PlanPdfExportService:
    """Print plans to PDF with one headless Chromium shared by every export.

    The browser is the state this class keeps between calls: it is started on
    the first export, reused by every later one, and closed by `close` when
    the app stops. A lock makes two exports that arrive together start one
    browser, not two.
    """

    def __init__(self, *, frontend_base_url: str) -> None:
        """Remember where the print page is served. No browser is started yet.

        Starting Chromium here would slow every app start and would stop the
        app from starting on a machine without Chromium, which only the export
        needs.

        Args:
            frontend_base_url: Where the React app is served, with no trailing
                slash, such as `http://localhost:5173`.
        """
        self._frontend_base_url = frontend_base_url
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._browser_start_lock = asyncio.Lock()

    async def render_plan_pdf(
        self,
        *,
        plan_id: UUID,
        person_id: UUID,
        plan_pdf_export_options: PlanPdfExportOptions,
        plan_pdf_viewer_settings: PlanPdfViewerSettings,
    ) -> bytes:
        """Print one plan's cover page and chosen tabs, and return the PDF bytes.

        The caller has already checked that the person owns the plan. The page
        size, margins, page numbers and colors all come from the print page's
        CSS, which is why `prefer_css_page_size` is on and Chromium's own
        header and footer are off. The browser context takes the person's
        language and time zone, because the print page writes dates with the
        browser's own settings and Chromium would otherwise use the server's.

        Args:
            plan_id: The plan to print.
            person_id: The person who asked. The print page loads the plan as
                this person.
            plan_pdf_export_options: The tabs and colors the person picked.
            plan_pdf_viewer_settings: The language and time zone of the
                person's browser. A missing value keeps Chromium's default.

        Returns:
            The bytes of a PDF file.

        Raises:
            PdfRendererUnavailable: Chromium is not installed, or the print
                page's address could not be opened.
            PlanPrintPageFailed: The print page could not load the plan.
            PlanPrintPageTimedOut: The print page did not finish in time.
        """
        browser = await self._start_browser_once()
        browser_context = await browser.new_context(
            viewport=LETTER_PAGE_VIEWPORT,
            color_scheme=plan_pdf_export_options.color_scheme,
            locale=plan_pdf_viewer_settings.locale,
            timezone_id=plan_pdf_viewer_settings.time_zone_name,
        )
        try:
            await browser_context.add_init_script(
                script=build_selected_person_script(person_id=person_id)
            )
            page = await browser_context.new_page()
            page.on(event="pageerror", f=_log_print_page_error)
            print_page_url = build_plan_print_page_url(
                frontend_base_url=self._frontend_base_url,
                plan_id=plan_id,
                plan_pdf_export_options=plan_pdf_export_options,
            )
            await self._open_print_page(page=page, print_page_url=print_page_url)
            await self._wait_until_print_page_is_ready(page=page)
            return await page.pdf(print_background=True, prefer_css_page_size=True)
        finally:
            await browser_context.close()

    async def close(self) -> None:
        """Close the browser and the Playwright driver, if an export started them."""
        if self._browser is not None:
            await self._browser.close()
            self._browser = None
        if self._playwright is not None:
            await self._playwright.stop()
            self._playwright = None

    async def _start_browser_once(self) -> Browser:
        """Return the running browser, starting it on the first call.

        A browser that has crashed or was closed reports that it is no longer
        connected, and a new one is started in its place, so one crash does
        not break every later export.

        Returns:
            A connected headless Chromium.

        Raises:
            PdfRendererUnavailable: Chromium is not installed on this machine.
        """
        async with self._browser_start_lock:
            if self._browser is not None and self._browser.is_connected():
                return self._browser
            if self._playwright is None:
                self._playwright = await async_playwright().start()
            try:
                self._browser = await self._playwright.chromium.launch()
            except PlaywrightError as launch_error:
                raise PdfRendererUnavailable(
                    "Chromium is not installed for PDF export. "
                    "Run `make chromium` and try again."
                ) from launch_error
            return self._browser

    async def _open_print_page(self, *, page: Page, print_page_url: str) -> None:
        """Open the print page, and explain a refused connection in plain words.

        Args:
            page: A new browser tab.
            print_page_url: The print page address for this export.

        Raises:
            PdfRendererUnavailable: Nothing answered at the frontend address.
        """
        try:
            await page.goto(url=print_page_url, wait_until="domcontentloaded")
        except PlaywrightError as navigation_error:
            raise PdfRendererUnavailable(
                f"The print page at {self._frontend_base_url} could not be opened. "
                f"Start the frontend with `make fe`, or set {FRONTEND_BASE_URL_VARIABLE} "
                "to the address the app is served from."
            ) from navigation_error

    async def _wait_until_print_page_is_ready(self, *, page: Page) -> None:
        """Wait for the print page to say it is ready or that it failed.

        The print page sets `data-print-state` to `ready` once the plan, the
        chosen tabs, every picture and every font have loaded, and to `failed`
        with a sentence in `data-print-error` when a request fails. Printing
        before `ready` would save blank pictures and fallback fonts.

        Args:
            page: The tab showing the print page.

        Raises:
            PlanPrintPageFailed: The page reported that it failed.
            PlanPrintPageTimedOut: The page reported neither in time.
        """
        try:
            await page.wait_for_selector(
                selector=PRINT_PAGE_FINISHED_SELECTOR,
                timeout=PRINT_PAGE_READY_TIMEOUT_MS,
            )
        except PlaywrightTimeoutError as timeout_error:
            raise PlanPrintPageTimedOut(
                "The plan did not finish loading for the PDF in time. Try again."
            ) from timeout_error
        print_state = await page.get_attribute(
            selector=PRINT_PAGE_STATE_SELECTOR, name="data-print-state"
        )
        if print_state == "ready":
            return
        print_error_message = await page.get_attribute(
            selector=PRINT_PAGE_STATE_SELECTOR, name="data-print-error"
        )
        raise PlanPrintPageFailed(
            print_error_message or "The plan could not be loaded for the PDF."
        )


def _log_print_page_error(page_error: PlaywrightError) -> None:
    """Log a script error thrown on the print page.

    The error happens inside Chromium, so without this line it would never
    reach the API's log, and a blank section in the PDF would have no
    explanation.
    """
    logger.warning(msg=f"The print page threw an error: {page_error}")
