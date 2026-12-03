"""HTTP routes for the picture a person uploads as a plan's hero.

The plan screen's hero toggle offers the city photo, the location photo, and
the person's own picture. The Overview tab uploads or replaces that picture
with `PUT`, removes it with `DELETE`, and the hero's `<img>` tag loads it with
`GET`. The two write routes take the plan from `OwnedPlanId`, which checks the
person in `X-Person-Id` owns the plan, and return the whole `Plan`, so the page
replaces its copy and shows the new `custom_image_url` and display mode at
once. The functions are plain `def` so FastAPI runs the blocking database calls
on a worker thread.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, UploadFile

from backend.api.image_upload import (
    build_immutable_image_response,
    read_image_upload_within_limit,
)
from backend.api.plan_dependencies import OwnedPlanId, PlanServiceDependency
from backend.plan.plan_custom_image_service import PlanCustomImageService
from backend.plan.plan_reference_image import (
    REFERENCE_IMAGE_MEDIA_TYPE,
)
from backend.schemas.models import Plan

plan_custom_image_router = APIRouter(
    prefix="/plans/{plan_id}/custom-image", tags=["Plan custom image"]
)


def plan_custom_image_service_from_app(request: Request) -> PlanCustomImageService:
    """Return the `PlanCustomImageService` built when the process started.

    `main.py` stores that one instance on the app, so a route does not open a
    new Postgres connection.

    Args:
        request: The current HTTP request. Its app holds the service.

    Returns:
        The process-wide plan custom image service.
    """
    return request.app.state.plan_custom_image_service


PlanCustomImageServiceDependency = Annotated[
    PlanCustomImageService, Depends(dependency=plan_custom_image_service_from_app)
]


@plan_custom_image_router.put(path="", response_model=Plan)
def upload_plan_custom_image(
    *,
    image: UploadFile,
    plan_id: OwnedPlanId,
    plan_custom_image_service: PlanCustomImageServiceDependency,
    plan_service: PlanServiceDependency,
) -> Plan:
    """Save the uploaded file as the plan's hero picture, show it, and return the plan.

    The browser sends the file as `multipart/form-data` (the encoding a form
    uses for a file) in a field named `image`. `read_image_upload_within_limit`
    refuses a file over the shared size limit without reading it whole into
    memory. The service shrinks the picture before it is stored and sets the
    plan's hero to `custom`. The plan is read again afterwards, so the response
    carries the new `custom_image_url`, the sessions, and the hero photos, the same
    as a page load.

    Raises:
        HTTPException: 413 when the file is over the size limit.
        UnreadableImage: The file is not an image Pillow can open (HTTP 422).
    """
    uploaded_image_bytes = read_image_upload_within_limit(
        uploaded_file=image, file_noun="picture"
    )
    plan_custom_image_service.store_custom_image(
        plan_id=plan_id, uploaded_image_bytes=uploaded_image_bytes
    )
    return plan_service.get_plan(plan_id=plan_id)


@plan_custom_image_router.delete(path="", response_model=Plan)
def remove_plan_custom_image(
    *,
    plan_id: OwnedPlanId,
    plan_custom_image_service: PlanCustomImageServiceDependency,
    plan_service: PlanServiceDependency,
) -> Plan:
    """Remove the plan's hero picture and return the plan.

    A hero that was showing the picture goes back to the city photo. Removing a
    picture that does not exist succeeds, because the result the screen wants
    (no picture) is already true.
    """
    plan_custom_image_service.remove_custom_image(plan_id=plan_id)
    return plan_service.get_plan(plan_id=plan_id)


@plan_custom_image_router.get(
    path="",
    response_class=Response,
    responses={200: {"content": {REFERENCE_IMAGE_MEDIA_TYPE: {}}}},
)
def get_plan_custom_image(
    *,
    plan_id: UUID,
    plan_custom_image_service: PlanCustomImageServiceDependency,
) -> Response:
    """Send the plan's hero picture as an image file.

    The hero loads this path in an `<img>` tag through `Plan.custom_image_url`.
    The response is the JPEG bytes themselves, not JSON, so the browser can show
    and cache it like any other image. Unlike the write routes, this one takes
    the plain `plan_id` and not `OwnedPlanId`: an `<img>` tag cannot send the
    `X-Person-Id` header, so an ownership check would answer 400 for every
    hero. The shot and mood board image routes work the same way. The plan id is
    a random UUID that only the owner's plan response contains.

    Raises:
        PlanCustomImageNotFound: The plan has no custom picture (HTTP 404).
    """
    custom_image = plan_custom_image_service.get_custom_image(plan_id=plan_id)
    return build_immutable_image_response(
        image_bytes=custom_image.image_bytes, media_type=REFERENCE_IMAGE_MEDIA_TYPE
    )
