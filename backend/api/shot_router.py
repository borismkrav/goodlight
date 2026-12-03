"""HTTP routes for a plan's shot list.

The plan's Shots tab reads the list of locations, setups, and shots, adds and
edits all three, copies a shot or a setup, saves a drag, sets how far a shot has got on
the shoot day, accepts, dismisses, or removes a shot, and uploads and loads each
shot's reference picture here, and sets a Pinterest pin's picture as one.
Every route has the plan in its path and takes it from `OwnedPlanId`, which
checks the person in `X-Person-Id` owns the plan, so one person cannot read or
change another person's shots. The picture route is the one exception, and its
docstring says why. Session tools write the same rows through `ShotService`, so a
suggestion from Claude shows up on the tab as a `suggested` row. The functions
are plain `def` so FastAPI runs the blocking database calls on a worker thread.

The setup routes sit under `/setups` and the location routes under
`/locations`. Both are declared before the `/{shot_id}` routes, so a request for
`/setups` or `/locations` is never read as a shot id.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, UploadFile

from backend.api.image_upload import (
    build_immutable_image_response,
    read_image_upload_within_limit,
)
from backend.api.pinterest_router import PinterestServiceDependency
from backend.api.plan_dependencies import OwnedPlanId
from backend.plan.plan_reference_image import (
    REFERENCE_IMAGE_MEDIA_TYPE,
)
from backend.plan.shot_service import ShotService
from backend.schemas.pinterest_models import SetShotImageFromPinterestBody
from backend.schemas.shot_models import (
    NewShot,
    NewShotLocation,
    NewShotSetup,
    Shot,
    ShotArrangement,
    ShotCaptureStatusChange,
    ShotList,
    ShotLocation,
    ShotLocationUpdate,
    ShotSetup,
    ShotSetupUpdate,
    ShotStatusChange,
    ShotUpdate,
)

shot_router = APIRouter(prefix="/plans/{plan_id}/shots", tags=["Shots"])


def shot_service_from_app(request: Request) -> ShotService:
    """Return the `ShotService` built when the process started.

    `main.py` stores that one instance on the app, so a route does not open a
    new Postgres connection.

    Args:
        request: The current HTTP request. Its app holds the service.

    Returns:
        The process-wide shot service.
    """
    return request.app.state.shot_service


ShotServiceDependency = Annotated[
    ShotService, Depends(dependency=shot_service_from_app)
]


@shot_router.get(path="", response_model=ShotList)
def list_shot_list(
    *, plan_id: OwnedPlanId, shot_service: ShotServiceDependency
) -> ShotList:
    """Return the plan's locations, its setups, and its suggested and accepted shots, in display order.

    Removed shots are left out. They stay stored so Claude does not suggest
    them again.
    """
    return shot_service.list_shot_list(plan_id=plan_id)


@shot_router.post(path="", response_model=Shot)
def add_shot(
    *, body: NewShot, plan_id: OwnedPlanId, shot_service: ShotServiceDependency
) -> Shot:
    """Add a shot at the end of its setup, already accepted, and return it.

    Raises:
        ShotRejected: The shot names a kit item or a setup that is not on the plan, or
            needs a light that does not happen inside the shoot window (HTTP 409).
    """
    return shot_service.add_shot(plan_id=plan_id, new_shot=body)


@shot_router.post(path="/locations", response_model=ShotLocation)
def add_shot_location(
    *, body: NewShotLocation, plan_id: OwnedPlanId, shot_service: ShotServiceDependency
) -> ShotLocation:
    """Add a location at the end of the plan's locations and return it. It starts with no setup."""
    return shot_service.add_shot_location(plan_id=plan_id, new_shot_location=body)


@shot_router.patch(path="/locations/{shot_location_id}", response_model=ShotLocation)
def update_shot_location(
    *,
    body: ShotLocationUpdate,
    shot_location_id: UUID,
    plan_id: OwnedPlanId,
    shot_service: ShotServiceDependency,
) -> ShotLocation:
    """Rename one location and return it. Its setups stay under it.

    Raises:
        ShotLocationNotFound: The plan has no location with this id (HTTP 404).
    """
    return shot_service.update_shot_location(
        plan_id=plan_id,
        shot_location_id=shot_location_id,
        shot_location_update=body,
    )


@shot_router.delete(path="/locations/{shot_location_id}", status_code=204)
def delete_shot_location(
    *,
    shot_location_id: UUID,
    plan_id: OwnedPlanId,
    shot_service: ShotServiceDependency,
) -> Response:
    """Delete a location. Its setups stay on the list, with no location. The response has no body.

    Raises:
        ShotLocationNotFound: The plan has no location with this id (HTTP 404).
    """
    shot_service.delete_shot_location(
        plan_id=plan_id, shot_location_id=shot_location_id
    )
    return Response(status_code=204)


@shot_router.post(path="/setups", response_model=ShotSetup)
def add_shot_setup(
    *, body: NewShotSetup, plan_id: OwnedPlanId, shot_service: ShotServiceDependency
) -> ShotSetup:
    """Add a setup at the end of the plan's setups and return it.

    Raises:
        ShotRejected: The setup names a location that is not on the plan (HTTP 409).
    """
    return shot_service.add_shot_setup(plan_id=plan_id, new_shot_setup=body)


@shot_router.patch(path="/setups/{shot_setup_id}", response_model=ShotSetup)
def update_shot_setup(
    *,
    body: ShotSetupUpdate,
    shot_setup_id: UUID,
    plan_id: OwnedPlanId,
    shot_service: ShotServiceDependency,
) -> ShotSetup:
    """Change the fields sent in the body of one setup and return it.

    A field left out keeps its value, and a location sent as null takes the
    setup out of its location.

    Raises:
        ShotSetupNotFound: The plan has no setup with this id (HTTP 404).
        ShotRejected: The name was cleared, or the location is not on the plan (HTTP 409).
    """
    return shot_service.update_shot_setup(
        plan_id=plan_id, shot_setup_id=shot_setup_id, shot_setup_update=body
    )


@shot_router.post(path="/setups/{shot_setup_id}/duplicate", response_model=ShotSetup)
def duplicate_shot_setup(
    *,
    shot_setup_id: UUID,
    plan_id: OwnedPlanId,
    shot_service: ShotServiceDependency,
) -> ShotSetup:
    """Copy a setup and its accepted shots to the place below it, and return the copy.

    Raises:
        ShotSetupNotFound: The plan has no setup with this id (HTTP 404).
    """
    return shot_service.duplicate_shot_setup(
        plan_id=plan_id, shot_setup_id=shot_setup_id
    )


@shot_router.delete(path="/setups/{shot_setup_id}", status_code=204)
def delete_shot_setup(
    *,
    shot_setup_id: UUID,
    plan_id: OwnedPlanId,
    shot_service: ShotServiceDependency,
) -> Response:
    """Delete a setup. Its shots stay on the list, unassigned. The response has no body.

    Raises:
        ShotSetupNotFound: The plan has no setup with this id (HTTP 404).
    """
    shot_service.delete_shot_setup(plan_id=plan_id, shot_setup_id=shot_setup_id)
    return Response(status_code=204)


@shot_router.put(path="/arrangement", response_model=ShotList)
def arrange_shots(
    *,
    body: ShotArrangement,
    plan_id: OwnedPlanId,
    shot_service: ShotServiceDependency,
) -> ShotList:
    """Save the order of the setups and which setup each shot is in, then return the list.

    Raises:
        ShotRejected: The arrangement is not exactly the setups and shots on the list (HTTP 409).
    """
    return shot_service.arrange_shots(plan_id=plan_id, shot_arrangement=body)


@shot_router.patch(path="/{shot_id}", response_model=Shot)
def update_shot(
    *,
    body: ShotUpdate,
    shot_id: UUID,
    plan_id: OwnedPlanId,
    shot_service: ShotServiceDependency,
) -> Shot:
    """Change the fields sent in the body of one shot and return it.

    A field left out keeps its value, and a field sent as null is cleared.

    Raises:
        ShotNotFound: The plan has no shot with this id (HTTP 404).
        ShotRejected: The kit item or setup is not on the plan, the light does not happen
            inside the shoot window, or the title was cleared (HTTP 409).
    """
    return shot_service.update_shot(plan_id=plan_id, shot_id=shot_id, shot_update=body)


@shot_router.post(path="/{shot_id}/status", response_model=Shot)
def set_shot_status(
    *,
    body: ShotStatusChange,
    shot_id: UUID,
    plan_id: OwnedPlanId,
    shot_service: ShotServiceDependency,
) -> Shot:
    """Accept a suggested shot, or remove a shot from the list, and return it.

    Raises:
        ShotNotFound: The plan has no shot with this id (HTTP 404).
    """
    return shot_service.set_shot_status(
        plan_id=plan_id, shot_id=shot_id, shot_status=body.shot_status
    )


@shot_router.post(path="/{shot_id}/duplicate", response_model=Shot)
def duplicate_shot(
    *,
    shot_id: UUID,
    plan_id: OwnedPlanId,
    shot_service: ShotServiceDependency,
) -> Shot:
    """Copy an accepted shot to the place right below it, and return the copy.

    Raises:
        ShotNotFound: The plan has no accepted shot with this id (HTTP 404).
    """
    return shot_service.duplicate_shot(plan_id=plan_id, shot_id=shot_id)


@shot_router.post(path="/{shot_id}/capture-status", response_model=Shot)
def set_shot_capture_status(
    *,
    body: ShotCaptureStatusChange,
    shot_id: UUID,
    plan_id: OwnedPlanId,
    shot_service: ShotServiceDependency,
) -> Shot:
    """Set how far a shot has got on the shoot day, and return it.

    Raises:
        ShotNotFound: The plan has no shot with this id (HTTP 404).
    """
    return shot_service.set_capture_status(
        plan_id=plan_id, shot_id=shot_id, capture_status=body.capture_status
    )


@shot_router.put(path="/{shot_id}/reference-image", response_model=Shot)
def upload_shot_reference_image(
    *,
    image: UploadFile,
    shot_id: UUID,
    plan_id: OwnedPlanId,
    shot_service: ShotServiceDependency,
) -> Shot:
    """Save the uploaded file as the shot's reference picture and return the shot.

    The browser sends the file as `multipart/form-data` (the encoding a form
    uses for a file) in a field named `image`. `read_image_upload_within_limit`
    refuses a file over the shared size limit without reading it whole into
    memory. The service shrinks the picture before it is stored. The returned
    shot carries the new `reference_image_url`.

    Raises:
        HTTPException: 413 when the file is over the size limit.
        UnreadableImage: The file is not an image Pillow can open (HTTP 422).
        ShotNotFound: The plan has no shot with this id (HTTP 404).
    """
    uploaded_image_bytes = read_image_upload_within_limit(
        uploaded_file=image, file_noun="picture"
    )
    return shot_service.set_reference_image(
        plan_id=plan_id, shot_id=shot_id, uploaded_image_bytes=uploaded_image_bytes
    )


@shot_router.put(path="/{shot_id}/reference-image/pinterest", response_model=Shot)
def set_shot_reference_image_from_pinterest(
    *,
    body: SetShotImageFromPinterestBody,
    shot_id: UUID,
    plan_id: OwnedPlanId,
    shot_service: ShotServiceDependency,
    pinterest_service: PinterestServiceDependency,
) -> Shot:
    """Download a Pinterest pin's picture and set it as the shot's reference picture.

    The Shots tab calls this when a pin from the Pinterest panel is dropped on a
    shot's picture. The server downloads the picture itself
    (`PinterestService.download_pin_image`), because the browser cannot read
    another site's picture bytes, and then stores it exactly like an upload:
    shrunk to a JPEG of at most 2048 pixels. Nothing is added to the mood board.

    Raises:
        PinterestUnavailable: The picture could not be downloaded (HTTP 502).
        UnreadableImage: What Pinterest sent is not an image Pillow can open (HTTP 422).
        ShotNotFound: The plan has no shot with this id (HTTP 404).
    """
    downloaded_image_bytes = pinterest_service.download_pin_image(
        image_url=body.image_url
    )
    return shot_service.set_reference_image(
        plan_id=plan_id, shot_id=shot_id, uploaded_image_bytes=downloaded_image_bytes
    )


@shot_router.delete(path="/{shot_id}/reference-image", response_model=Shot)
def remove_shot_reference_image(
    *, shot_id: UUID, plan_id: OwnedPlanId, shot_service: ShotServiceDependency
) -> Shot:
    """Remove the shot's reference picture and return the shot, which now has no picture.

    Raises:
        ShotNotFound: The plan has no shot with this id (HTTP 404).
    """
    return shot_service.remove_reference_image(plan_id=plan_id, shot_id=shot_id)


@shot_router.get(
    path="/{shot_id}/reference-image",
    response_class=Response,
    responses={200: {"content": {REFERENCE_IMAGE_MEDIA_TYPE: {}}}},
)
def get_shot_reference_image(
    *, shot_id: UUID, plan_id: UUID, shot_service: ShotServiceDependency
) -> Response:
    """Send a shot's reference picture as an image file.

    Shot cards load this path in an `<img>` tag through
    `Shot.reference_image_url`. The response is the JPEG bytes themselves, not
    JSON, so the browser can show and cache it like any other image. Unlike the
    other routes, this one takes the plain `plan_id` and not `OwnedPlanId`: an
    `<img>` tag cannot send the `X-Person-Id` header, so an ownership check
    would answer 400 for every card. The moodboard image route works the same
    way. The two ids are random UUIDs that only the owner's list response
    contains, and the stored function still requires the shot to belong to the
    plan.

    Raises:
        ShotNotFound: The plan has no such shot, or the shot has no picture (HTTP 404).
    """
    reference_image = shot_service.get_reference_image(plan_id=plan_id, shot_id=shot_id)
    return build_immutable_image_response(
        image_bytes=reference_image.image_bytes, media_type=REFERENCE_IMAGE_MEDIA_TYPE
    )
