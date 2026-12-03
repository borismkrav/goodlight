"""Turns the plan and session services' expected errors into HTTP error responses.

The services raise plain exceptions such as `PlanNotFound` and know nothing
about HTTP. Registering them here, once, keeps every route free of repeated
try/except blocks. A missing person, plan, session, card, or contact is a 404. A
request the plan or the card cannot accept right now is a 409. An uploaded
file that is not an image is a 422. A PDF export that Chromium or the
print page could not finish is a 502, 503, or 504 with the reason as `detail`. A
Pinterest search or picture download that failed is a 502.
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from backend.agent.agent_service import SessionNotFound
from backend.api.image_upload import TOO_MANY_PIXELS_MESSAGE, UNREADABLE_IMAGE_MESSAGE
from backend.bin.uploaded_image import ImageHasTooManyPixels, UnreadableImage
from backend.pinterest.pinterest_service import PinterestUnavailable
from backend.plan.plan_custom_image_service import PlanCustomImageNotFound
from backend.plan.plan_gear_service import PlanGearNotFound, PlanGearRejected
from backend.plan.plan_location_service import (
    LocationOptionNotFound,
    LocationOptionRejected,
)
from backend.plan.plan_note_service import PlanNoteChangedElsewhere, PlanNoteNotFound
from backend.plan.plan_participant_service import (
    PlanParticipantNotFound,
    PlanParticipantRejected,
)
from backend.plan.plan_pdf_export_service import (
    PdfRendererUnavailable,
    PlanPrintPageFailed,
    PlanPrintPageTimedOut,
)
from backend.plan.plan_reference_service import (
    PlanReferenceFolderNotFound,
    PlanReferenceNotFound,
    PlanReferenceRejected,
)
from backend.plan.plan_service import (
    PlanDescriptionChangedElsewhere,
    PlanNotFound,
    ReplyRejected,
    ScheduleChangeRejected,
)
from backend.plan.shoot_chart_window import ChartUnavailable
from backend.plan.shot_service import (
    ShotLocationNotFound,
    ShotNotFound,
    ShotRejected,
    ShotSetupNotFound,
)
from backend.plan.timeline_service import (
    TimelineEntryNotFound,
    TimelineRejected,
)
from backend.plan.weather_chart_service import ForecastNotYetAvailable
from backend.user.gear_service import (
    GearCardActionRejected,
    GearItemChangeRejected,
    GearItemNotOwned,
    GearProposalNotFound,
)
from backend.user.participant_service import ParticipantNotFound
from backend.user.user_service import PersonNotFound

# The `detail` sentence each "not found" error is answered with. Every error
# here is a 404, and only the sentence differs, so one handler reads it from
# this table. A missing id and an id that belongs to another plan, session, or
# person look the same, so the answer never says which one it was.
NOT_FOUND_DETAILS: dict[type[Exception], str] = {
    PersonNotFound: "person not found",
    PlanNotFound: "plan not found",
    SessionNotFound: "session not found",
    LocationOptionNotFound: "location option not found",
    GearProposalNotFound: "gear card not found",
    GearItemNotOwned: "gear item not found",
    PlanGearNotFound: "plan gear not found",
    ShotNotFound: "shot not found",
    ShotSetupNotFound: "shot setup not found",
    ShotLocationNotFound: "shot location not found",
    PlanReferenceNotFound: "plan reference not found",
    PlanReferenceFolderNotFound: "plan reference folder not found",
    PlanNoteNotFound: "plan note not found",
    PlanCustomImageNotFound: "plan custom image not found",
    ParticipantNotFound: "participant not found",
    PlanParticipantNotFound: "plan participant not found",
    TimelineEntryNotFound: "timeline entry not found",
}


def _find_not_found_detail(*, exception: Exception) -> str:
    """Return the table's sentence for this error or for the nearest parent class in the table.

    Starlette sends a subclass of a registered error to the parent's handler,
    so the lookup walks the class's parents instead of reading only its own
    type, and a future subclass still gets its parent's sentence.
    """
    for exception_class in type(exception).__mro__:
        if exception_class in NOT_FOUND_DETAILS:
            return NOT_FOUND_DETAILS[exception_class]
    return "not found"


async def _not_found(request: Request, exception: Exception) -> JSONResponse:
    """Return 404 with the sentence `NOT_FOUND_DETAILS` gives this error."""
    return JSONResponse(
        status_code=404,
        content={"detail": _find_not_found_detail(exception=exception)},
    )


async def _unreadable_image(request: Request, exception: Exception) -> JSONResponse:
    """Return 422 for an uploaded file that is not an image the app can read.

    Five upload routes store a picture, and every one of them gets this
    answer from the one place, with the sentence in `UNREADABLE_IMAGE_MESSAGE`.
    """
    return JSONResponse(status_code=422, content={"detail": UNREADABLE_IMAGE_MESSAGE})


async def _image_has_too_many_pixels(
    request: Request, exception: Exception
) -> JSONResponse:
    """Return 422 for a real picture with more pixels than the server decodes.

    It is not answered as "not an image", because the file is a picture: the
    sentence in `TOO_MANY_PIXELS_MESSAGE` names the limit and asks for a smaller
    copy.
    """
    return JSONResponse(status_code=422, content={"detail": TOO_MANY_PIXELS_MESSAGE})


async def _conflict(request: Request, exception: Exception) -> JSONResponse:
    """Return 409 with the reason a plan, a card, or a gear item refused this request.

    Every exception registered for this handler carries a `detail` string.
    """
    return JSONResponse(
        status_code=409, content={"detail": getattr(exception, "detail", "conflict")}
    )


async def _forecast_not_yet_available(
    request: Request, exception: Exception
) -> JSONResponse:
    """Return 409 with the reason and the date the forecast opens.

    The screen reads `available_on` to say when the weather will appear, so
    it never has to repeat the forecast horizon rule itself.
    """
    assert isinstance(exception, ForecastNotYetAvailable)
    return JSONResponse(
        status_code=409,
        content={
            "detail": exception.detail,
            "available_on": exception.available_on.isoformat(),
        },
    )


PDF_EXPORT_STATUS_CODES: dict[type[Exception], int] = {
    PdfRendererUnavailable: 503,
    PlanPrintPageFailed: 502,
    PlanPrintPageTimedOut: 504,
}


async def _pdf_export_failed(request: Request, exception: Exception) -> JSONResponse:
    """Return the PDF export's failure with its sentence as `detail`.

    Chromium missing or the frontend not running is 503, because the server
    cannot export at all until someone fixes the setup. A print page that
    could not load the plan is 502, because the failure came from the page
    the server depends on. A print page that never finished is 504.
    """
    status_code = PDF_EXPORT_STATUS_CODES[type(exception)]
    return JSONResponse(status_code=status_code, content={"detail": str(exception)})


async def _pinterest_unavailable(request: Request, exception: Exception) -> JSONResponse:
    """Return 502 with the sentence the Pinterest panel shows.

    Pinterest has no official API for the app to depend on, so a search or a
    picture download can fail for reasons the server cannot fix. 502 says the
    fault is on the far side of the server's own request.
    """
    assert isinstance(exception, PinterestUnavailable)
    return JSONResponse(status_code=502, content={"detail": exception.detail})


def register_plan_error_handlers(app: FastAPI) -> None:
    """Attach the 404, 409, 422, 502, and PDF export handlers for every API route.

    Args:
        app: The FastAPI app that includes the API routers.
    """
    for not_found_error in NOT_FOUND_DETAILS:
        app.add_exception_handler(exc_class_or_status_code=not_found_error, handler=_not_found)
    for conflict_error in (
        ReplyRejected,
        ScheduleChangeRejected,
        LocationOptionRejected,
        ChartUnavailable,
        GearCardActionRejected,
        GearItemChangeRejected,
        PlanGearRejected,
        ShotRejected,
        PlanReferenceRejected,
        PlanParticipantRejected,
        TimelineRejected,
        PlanNoteChangedElsewhere,
        PlanDescriptionChangedElsewhere,
    ):
        app.add_exception_handler(exc_class_or_status_code=conflict_error, handler=_conflict)
    app.add_exception_handler(
        exc_class_or_status_code=ForecastNotYetAvailable,
        handler=_forecast_not_yet_available,
    )
    app.add_exception_handler(
        exc_class_or_status_code=UnreadableImage, handler=_unreadable_image
    )
    app.add_exception_handler(
        exc_class_or_status_code=ImageHasTooManyPixels,
        handler=_image_has_too_many_pixels,
    )
    app.add_exception_handler(
        exc_class_or_status_code=PinterestUnavailable, handler=_pinterest_unavailable
    )
    for pdf_export_error in PDF_EXPORT_STATUS_CODES:
        app.add_exception_handler(
            exc_class_or_status_code=pdf_export_error, handler=_pdf_export_failed
        )
