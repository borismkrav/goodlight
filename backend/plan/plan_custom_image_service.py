"""Own a plan's custom hero picture: store it, remove it, and read its bytes.

`PlanCustomImageService` is the one owner of `planner.plan_custom_image`. The
plan screen's hero shows the city photo, the chosen location's photo, or a
picture the person uploaded. This class handles the third choice:

1. `store_custom_image` shrinks an upload and saves it, replacing an earlier
   one, and the stored function also sets the plan's hero to `custom`.
2. `remove_custom_image` deletes the picture, and the stored function sets the
   hero back to `city` when it was showing the picture.
3. `get_custom_image` reads the stored bytes for the image route.

Both write methods change the plan's `photo_display_mode` in the same stored
function call as the picture row, so the plan never says `custom` without a
picture or keeps a picture it is not showing right after an upload. The methods
return nothing about the plan: the route reads the plan again with
`PlanService.get_plan`, which attaches the sessions and hero photos the screen
needs.

Every method takes a plan id the caller has already checked: the write routes
checked that the person owns the plan. The image route does not, because an
`<img>` tag cannot send the `X-Person-Id` header.
"""

from uuid import UUID

from backend.bin.db_service import DbService
from backend.plan.plan_reference_image import shrink_to_longest_side_jpeg
from backend.plan.plan_service import PlanNotFound
from backend.schemas.plan_custom_image_models import (
    ChangedPlanCustomImage,
    PlanCustomImage,
)


class PlanCustomImageNotFound(Exception):
    """Raised when a plan has no custom hero picture to send."""


class PlanCustomImageService:
    """Store, remove, and read the custom hero picture of a plan.

    The class is built once in `main.py` with the database connection, and the
    tests replace the connection with a fake.
    """

    def __init__(self, *, db_service: DbService) -> None:
        """Keep the connection the methods call through.

        Args:
            db_service: Runs the `planner.*_plan_custom_image` stored functions.
        """
        self._db_service = db_service

    def store_custom_image(self, *, plan_id: UUID, uploaded_image_bytes: bytes) -> None:
        """Shrink an uploaded picture and store it as the plan's custom hero.

        The picture is shrunk before it is stored, so `planner.plan_custom_image`
        only ever holds a JPEG whose longer side is at most 2048 pixels, never
        the original file of several megabytes. The aspect ratio is kept, so
        nothing is cropped in storage; the hero decides how to fit it. A plan
        has one picture, so a second upload replaces the first. The stored
        function also sets the plan's hero to `custom`.

        Args:
            plan_id: The plan the picture is for.
            uploaded_image_bytes: The file the browser uploaded.

        Raises:
            UnreadableImage: The file is not an image Pillow can open.
            PlanNotFound: No plan has this id.
        """
        shrunk_jpeg_bytes = shrink_to_longest_side_jpeg(
            uploaded_image_bytes=uploaded_image_bytes
        )
        stored_image = self._db_service.call_sp_one_or_none(
            sp_name="planner.upsert_plan_custom_image",
            parameters={"_plan_id": plan_id, "_image_bytes": shrunk_jpeg_bytes},
            row_model=ChangedPlanCustomImage,
        )
        if stored_image is None:
            raise PlanNotFound

    def remove_custom_image(self, *, plan_id: UUID) -> None:
        """Delete the plan's custom picture so the hero falls back to the city photo.

        A plan with no custom picture is left unchanged, so repeating the call
        is safe. The stored function sets the hero back to `city` only when it
        was showing the custom picture.

        Args:
            plan_id: The plan whose picture is removed.
        """
        self._db_service.call_sp_many(
            sp_name="planner.delete_plan_custom_image",
            parameters={"_plan_id": plan_id},
            row_model=ChangedPlanCustomImage,
        )

    def get_custom_image(self, *, plan_id: UUID) -> PlanCustomImage:
        """Return the stored custom picture of a plan.

        This is the only method that hands the image bytes to the browser, and
        only the image route calls it, so listing plans never carries pictures.

        Args:
            plan_id: The plan whose picture the browser asked for.

        Returns:
            The picture.

        Raises:
            PlanCustomImageNotFound: The plan has no custom picture, or no plan
                has this id.
        """
        custom_image = self._db_service.call_sp_one_or_none(
            sp_name="planner.get_plan_custom_image",
            parameters={"_plan_id": plan_id},
            row_model=PlanCustomImage,
        )
        if custom_image is None:
            raise PlanCustomImageNotFound
        return custom_image
