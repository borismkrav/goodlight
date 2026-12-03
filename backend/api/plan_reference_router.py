"""HTTP routes for a plan's mood board.

The plan's Moodboard tab lists the references and folders, adds an uploaded
picture or a Pinterest pin, replaces the picture of a reference, edits a caption
or the tags, deletes a reference, manages folders, saves a drag, and loads each
picture here. Every route has the plan in its path
and takes it from `OwnedPlanId`, which checks the person in `X-Person-Id` owns
the plan, so one person cannot read or change another person's board. The
functions are plain `def` so FastAPI runs the blocking database calls on a
worker thread.

The fixed paths `/folders` and `/arrangement` are declared before the paths
that start with a reference id, so a path is never read as a reference id.
"""

from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    Form,
    Request,
    Response,
    UploadFile,
)

from backend.api.image_upload import (
    build_immutable_image_response,
    read_image_upload_within_limit,
)
from backend.api.pinterest_router import PinterestServiceDependency
from backend.api.plan_dependencies import OwnedPlanId
from backend.plan.plan_reference_image import (
    REFERENCE_IMAGE_MEDIA_TYPE,
)
from backend.plan.plan_reference_service import PlanReferenceService
from backend.schemas.pinterest_models import SavePinterestPinBody
from backend.schemas.plan_reference_models import (
    REFERENCE_CAPTION_MAX_LENGTH,
    PlanReference,
    PlanReferenceFolder,
    ReferenceArrangement,
    ReferenceCaptionChange,
    ReferenceFolderNameChange,
    ReferenceTagsChange,
    clean_original_file_name,
)

plan_reference_router = APIRouter(
    prefix="/plans/{plan_id}/references", tags=["Plan references"]
)


def plan_reference_service_from_app(request: Request) -> PlanReferenceService:
    """Return the `PlanReferenceService` built when the process started.

    `main.py` stores that one instance on the app, so a route does not open a
    new Postgres connection.

    Args:
        request: The current HTTP request. Its app holds the service.

    Returns:
        The process-wide plan reference service.
    """
    return request.app.state.plan_reference_service


PlanReferenceServiceDependency = Annotated[
    PlanReferenceService, Depends(dependency=plan_reference_service_from_app)
]


@plan_reference_router.get(path="", response_model=list[PlanReference])
def list_plan_references(
    *, plan_id: OwnedPlanId, plan_reference_service: PlanReferenceServiceDependency
) -> list[PlanReference]:
    """Return the plan's mood board references in board order, without image bytes."""
    return plan_reference_service.list_references(plan_id=plan_id)


@plan_reference_router.get(path="/folders", response_model=list[PlanReferenceFolder])
def list_plan_reference_folders(
    *, plan_id: OwnedPlanId, plan_reference_service: PlanReferenceServiceDependency
) -> list[PlanReferenceFolder]:
    """Return the plan's mood board folders from the top of the board down."""
    return plan_reference_service.list_folders(plan_id=plan_id)


@plan_reference_router.post(path="/folders", response_model=PlanReferenceFolder)
def add_plan_reference_folder(
    *,
    body: ReferenceFolderNameChange,
    plan_id: OwnedPlanId,
    plan_reference_service: PlanReferenceServiceDependency,
) -> PlanReferenceFolder:
    """Create an empty folder below the plan's other folders and return it.

    Raises:
        PlanReferenceRejected: The plan already has the most folders it may have (HTTP 409).
    """
    return plan_reference_service.add_folder(
        plan_id=plan_id, folder_name=body.folder_name
    )


@plan_reference_router.patch(
    path="/folders/{plan_reference_folder_id}", response_model=PlanReferenceFolder
)
def rename_plan_reference_folder(
    *,
    body: ReferenceFolderNameChange,
    plan_reference_folder_id: UUID,
    plan_id: OwnedPlanId,
    plan_reference_service: PlanReferenceServiceDependency,
) -> PlanReferenceFolder:
    """Rename a folder and return it.

    Raises:
        PlanReferenceFolderNotFound: The plan has no folder with this id (HTTP 404).
    """
    return plan_reference_service.rename_folder(
        plan_id=plan_id,
        plan_reference_folder_id=plan_reference_folder_id,
        folder_name=body.folder_name,
    )


@plan_reference_router.delete(
    path="/folders/{plan_reference_folder_id}", status_code=204
)
def delete_plan_reference_folder(
    *,
    plan_reference_folder_id: UUID,
    plan_id: OwnedPlanId,
    plan_reference_service: PlanReferenceServiceDependency,
) -> Response:
    """Delete a folder and every picture in it. The response has no body.

    Raises:
        PlanReferenceFolderNotFound: The plan has no folder with this id (HTTP 404).
    """
    plan_reference_service.delete_folder(
        plan_id=plan_id, plan_reference_folder_id=plan_reference_folder_id
    )
    return Response(status_code=204)


@plan_reference_router.put(path="/arrangement", response_model=list[PlanReference])
def arrange_plan_references(
    *,
    body: ReferenceArrangement,
    plan_id: OwnedPlanId,
    plan_reference_service: PlanReferenceServiceDependency,
) -> list[PlanReference]:
    """Save a drag: the order of the folders and the folder and place of each picture.

    The body names the whole board as it should look. The response is the
    references in the new board order.

    Raises:
        PlanReferenceRejected: The body is not exactly the stored board (HTTP 409).
    """
    return plan_reference_service.arrange_board(
        plan_id=plan_id, reference_arrangement=body
    )


@plan_reference_router.post(path="/upload", response_model=PlanReference)
def add_uploaded_reference(
    *,
    image: UploadFile,
    plan_id: OwnedPlanId,
    plan_reference_service: PlanReferenceServiceDependency,
    caption: Annotated[str, Form(max_length=REFERENCE_CAPTION_MAX_LENGTH)] = "",
    plan_reference_folder_id: Annotated[UUID | None, Form()] = None,
) -> PlanReference:
    """Save the uploaded file as a mood board picture and return the reference.

    The browser sends the file as `multipart/form-data` (the encoding a form
    uses for a file) in a field named `image`, with an optional `caption`
    field and an optional `plan_reference_folder_id` field. The folder field
    is sent when the picture is dropped on a folder, so it is stored there
    and not among the unsorted pictures. `read_image_upload_within_limit`
    refuses a file over the shared size limit without reading it whole into
    memory. The service shrinks the picture before it is stored.

    Raises:
        HTTPException: 413 when the file is over the size limit.
        UnreadableImage: The file is not an image Pillow can open (HTTP 422).
        PlanReferenceFolderNotFound: The plan has no folder with this id (HTTP 404).
    """
    uploaded_image_bytes = read_image_upload_within_limit(
        uploaded_file=image, file_noun="picture"
    )
    return plan_reference_service.add_uploaded_reference(
        plan_id=plan_id,
        uploaded_image_bytes=uploaded_image_bytes,
        caption=caption.strip(),
        original_file_name=clean_original_file_name(uploaded_file_name=image.filename),
        plan_reference_folder_id=plan_reference_folder_id,
    )


@plan_reference_router.post(path="/pinterest", response_model=PlanReference)
def save_pinterest_pin_as_reference(
    *,
    body: SavePinterestPinBody,
    plan_id: OwnedPlanId,
    plan_reference_service: PlanReferenceServiceDependency,
    pinterest_service: PinterestServiceDependency,
) -> PlanReference:
    """Copy a Pinterest pin's picture onto the plan's mood board and return the reference.

    The Pinterest panel calls this when a pin is dropped on the Moodboard tab
    or saved from its right-click menu. The server downloads the picture itself
    (`PinterestService.download_pin_image`), because the browser cannot read
    another site's picture bytes, and then stores it exactly like an upload:
    shrunk to a JPEG of at most 2048 pixels, so the board keeps the picture
    even if the pin is later removed from Pinterest. Pinterest's description
    of the picture becomes the caption (cut to the caption limit), and the
    pin's page is kept as the reference's source.

    Raises:
        PinterestUnavailable: The picture could not be downloaded (HTTP 502).
        UnreadableImage: What Pinterest sent is not an image Pillow can open (HTTP 422).
        PlanReferenceFolderNotFound: The plan has no folder with this id (HTTP 404).
    """
    downloaded_image_bytes = pinterest_service.download_pin_image(
        image_url=body.image_url
    )
    image_file_name = urlsplit(url=body.image_url).path.split("/")[-1]
    return plan_reference_service.add_uploaded_reference(
        plan_id=plan_id,
        uploaded_image_bytes=downloaded_image_bytes,
        caption=body.alt_text.strip()[:REFERENCE_CAPTION_MAX_LENGTH],
        original_file_name=clean_original_file_name(uploaded_file_name=image_file_name),
        plan_reference_folder_id=body.plan_reference_folder_id,
        source_url=body.pin_url,
    )


@plan_reference_router.put(path="/{plan_reference_id}/image", response_model=PlanReference)
def replace_reference_image(
    *,
    image: UploadFile,
    plan_reference_id: UUID,
    plan_id: OwnedPlanId,
    plan_reference_service: PlanReferenceServiceDependency,
) -> PlanReference:
    """Swap a reference's picture for the uploaded file and return the reference.

    The Moodboard tab calls this when a picked file has the same name as a
    picture on the board and the person chooses Replace. The file is sent as
    `multipart/form-data` in a field named `image`, like a first upload. The
    caption, tags, folder, and place of the reference are kept. The returned
    reference has a new `image_url`, so the tile shows the new picture.

    Raises:
        HTTPException: 413 when the file is over the size limit.
        UnreadableImage: The file is not an image Pillow can open (HTTP 422).
        PlanReferenceNotFound: The plan has no reference with this id (HTTP 404).
    """
    uploaded_image_bytes = read_image_upload_within_limit(
        uploaded_file=image, file_noun="picture"
    )
    return plan_reference_service.replace_reference_image(
        plan_id=plan_id,
        plan_reference_id=plan_reference_id,
        uploaded_image_bytes=uploaded_image_bytes,
        original_file_name=clean_original_file_name(uploaded_file_name=image.filename),
    )


@plan_reference_router.patch(path="/{plan_reference_id}", response_model=PlanReference)
def update_reference_caption(
    *,
    body: ReferenceCaptionChange,
    plan_reference_id: UUID,
    plan_id: OwnedPlanId,
    plan_reference_service: PlanReferenceServiceDependency,
) -> PlanReference:
    """Change a reference's caption and return the reference.

    Raises:
        PlanReferenceNotFound: The plan has no reference with this id (HTTP 404).
    """
    return plan_reference_service.update_caption(
        plan_id=plan_id, plan_reference_id=plan_reference_id, caption=body.caption
    )


@plan_reference_router.put(path="/{plan_reference_id}/tags", response_model=PlanReference)
def update_reference_tags(
    *,
    body: ReferenceTagsChange,
    plan_reference_id: UUID,
    plan_id: OwnedPlanId,
    plan_reference_service: PlanReferenceServiceDependency,
) -> PlanReference:
    """Replace a reference's tags and return the reference.

    `ReferenceTagsChange` cleans the tags (trim, lowercase, no repeats) and
    answers 422 for a tag that is too long or for more than 8 tags.

    Raises:
        PlanReferenceNotFound: The plan has no reference with this id (HTTP 404).
    """
    return plan_reference_service.update_tags(
        plan_id=plan_id, plan_reference_id=plan_reference_id, tags=body.tags
    )


@plan_reference_router.delete(path="/{plan_reference_id}", status_code=204)
def delete_reference(
    *,
    plan_reference_id: UUID,
    plan_id: OwnedPlanId,
    plan_reference_service: PlanReferenceServiceDependency,
) -> Response:
    """Delete a reference and its stored picture. The response has no body.

    Raises:
        PlanReferenceNotFound: The plan has no reference with this id (HTTP 404).
    """
    plan_reference_service.delete_reference(
        plan_id=plan_id, plan_reference_id=plan_reference_id
    )
    return Response(status_code=204)


@plan_reference_router.get(
    path="/{plan_reference_id}/image",
    response_class=Response,
    responses={200: {"content": {REFERENCE_IMAGE_MEDIA_TYPE: {}}}},
)
def get_reference_image(
    *,
    plan_reference_id: UUID,
    plan_id: UUID,
    plan_reference_service: PlanReferenceServiceDependency,
) -> Response:
    """Send a reference's picture as an image file.

    Tiles load this path in an `<img>` tag through `PlanReference.image_url`.
    The response is the JPEG bytes themselves, not JSON, so the browser can
    show and cache it like any other image. Unlike the other routes, this one
    takes the plain `plan_id` and not `OwnedPlanId`: an `<img>` tag cannot send
    the `X-Person-Id` header, so an ownership check would answer 400 for every
    tile. The profile photo route works the same way. The two ids are random
    UUIDs that only the owner's list response contains, and the stored function
    still requires the reference to belong to the plan.

    Raises:
        PlanReferenceNotFound: The plan has no such reference (HTTP 404).
    """
    reference_image = plan_reference_service.get_reference_image(
        plan_id=plan_id, plan_reference_id=plan_reference_id
    )
    return build_immutable_image_response(
        image_bytes=reference_image.image_bytes, media_type=REFERENCE_IMAGE_MEDIA_TYPE
    )
