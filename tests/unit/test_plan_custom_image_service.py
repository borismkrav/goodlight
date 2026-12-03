"""Checks that `PlanCustomImageService` shrinks uploads, keeps their shape, and reports missing plans.

A fake database keeps the pictures in memory and answers the
`planner.*_plan_custom_image` stored functions, so no Postgres is needed. A
wrong rule here would store a full-size phone photo, crop or stretch the
picture, store bytes that are not a JPEG, or answer a plan with no picture
with an empty 200 instead of a 404.
"""

import io
from datetime import UTC, datetime
from typing import cast
from uuid import UUID

import pytest
from PIL import Image

from backend.bin.db_service import DbService
from backend.bin.uploaded_image import UnreadableImage
from backend.plan.plan_custom_image_service import (
    PlanCustomImageNotFound,
    PlanCustomImageService,
)
from backend.plan.plan_reference_image import (
    REFERENCE_IMAGE_LONGEST_SIDE_PX,
)
from backend.plan.plan_service import PlanNotFound
from backend.schemas.plan_custom_image_models import (
    ChangedPlanCustomImage,
    PlanCustomImage,
)
from tests.unit.stored_function_db_fake import StoredFunctionDbFake

PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a1")
MISSING_PLAN_ID = UUID(int=0)
NOW = datetime(year=2026, month=10, day=23, hour=12, tzinfo=UTC)


class PlanCustomImageDb(StoredFunctionDbFake):
    """Stand-in for `DbService` that keeps one plan's custom picture in memory.

    Each method is named after the stored function it fakes. `PLAN_ID` is the
    only plan that exists.

    Attributes:
        image_bytes: The stored picture, or None when the plan has none.
        deleted_plan_ids: Every plan id `delete_plan_custom_image` received.
    """

    def __init__(self) -> None:
        """Start with a plan that has no custom picture."""
        self.image_bytes: bytes | None = None
        self.deleted_plan_ids: list[UUID] = []

    def upsert_plan_custom_image(
        self, *, plan_id: UUID, image_bytes: bytes
    ) -> ChangedPlanCustomImage | None:
        """Store the bytes for the known plan and return its id, or no row for any other id."""
        if plan_id != PLAN_ID:
            return None
        self.image_bytes = image_bytes
        return ChangedPlanCustomImage(plan_id=plan_id)

    def delete_plan_custom_image(self, *, plan_id: UUID) -> list[ChangedPlanCustomImage]:
        """Remove the picture and return the plan id, or no rows when there was none."""
        self.deleted_plan_ids.append(plan_id)
        if self.image_bytes is None:
            return []
        self.image_bytes = None
        return [ChangedPlanCustomImage(plan_id=plan_id)]

    def get_plan_custom_image(self, *, plan_id: UUID) -> PlanCustomImage | None:
        """Return the stored picture, or no row when the plan has none."""
        if plan_id != PLAN_ID or self.image_bytes is None:
            return None
        return PlanCustomImage(
            plan_id=plan_id, image_bytes=self.image_bytes, updated_at=NOW
        )


@pytest.fixture(name="custom_image_db")
def custom_image_db_fixture() -> PlanCustomImageDb:
    """Return a fake database with a plan that has no picture."""
    return PlanCustomImageDb()


@pytest.fixture(name="custom_image_service")
def custom_image_service_fixture(
    custom_image_db: PlanCustomImageDb,
) -> PlanCustomImageService:
    """Return the service over the fake database."""
    return PlanCustomImageService(db_service=cast(DbService, custom_image_db))


def build_png(*, width_px: int, height_px: int) -> bytes:
    """Build a solid PNG file of the given size."""
    image_buffer = io.BytesIO()
    Image.new(mode="RGB", size=(width_px, height_px), color=(200, 40, 40)).save(
        fp=image_buffer, format="PNG"
    )
    return image_buffer.getvalue()


def test_a_large_upload_is_stored_as_a_shrunk_jpeg_with_its_own_shape(
    custom_image_service: PlanCustomImageService, custom_image_db: PlanCustomImageDb
) -> None:
    """A 4000 by 1000 panorama becomes 2048 by 512, not a crop or a square."""
    custom_image_service.store_custom_image(
        plan_id=PLAN_ID,
        uploaded_image_bytes=build_png(width_px=4000, height_px=1000),
    )

    assert custom_image_db.image_bytes is not None
    with Image.open(fp=io.BytesIO(custom_image_db.image_bytes)) as stored_image:
        assert stored_image.format == "JPEG"
        assert stored_image.size == (REFERENCE_IMAGE_LONGEST_SIDE_PX, 512)


def test_a_small_upload_is_not_scaled_up(
    custom_image_service: PlanCustomImageService, custom_image_db: PlanCustomImageDb
) -> None:
    """A picture smaller than the limit keeps its pixels."""
    custom_image_service.store_custom_image(
        plan_id=PLAN_ID,
        uploaded_image_bytes=build_png(width_px=600, height_px=900),
    )

    assert custom_image_db.image_bytes is not None
    with Image.open(fp=io.BytesIO(custom_image_db.image_bytes)) as stored_image:
        assert stored_image.size == (600, 900)


def test_a_file_that_is_not_an_image_stores_nothing(
    custom_image_service: PlanCustomImageService, custom_image_db: PlanCustomImageDb
) -> None:
    """The service raises for the route's 422 and leaves the plan as it was."""
    with pytest.raises(UnreadableImage):
        custom_image_service.store_custom_image(
            plan_id=PLAN_ID, uploaded_image_bytes=b"not an image"
        )

    assert custom_image_db.image_bytes is None


def test_an_upload_for_an_unknown_plan_is_plan_not_found(
    custom_image_service: PlanCustomImageService,
) -> None:
    """The stored function returns no row, which the route answers with 404."""
    with pytest.raises(PlanNotFound):
        custom_image_service.store_custom_image(
            plan_id=MISSING_PLAN_ID,
            uploaded_image_bytes=build_png(width_px=100, height_px=100),
        )


def test_the_stored_picture_is_read_back(
    custom_image_service: PlanCustomImageService,
) -> None:
    """The image route gets the bytes that were stored."""
    custom_image_service.store_custom_image(
        plan_id=PLAN_ID, uploaded_image_bytes=build_png(width_px=100, height_px=100)
    )

    custom_image = custom_image_service.get_custom_image(plan_id=PLAN_ID)

    assert custom_image.image_bytes.startswith(b"\xff\xd8")


def test_a_plan_with_no_picture_has_nothing_to_read(
    custom_image_service: PlanCustomImageService,
) -> None:
    """The image route answers 404, so the hero falls back to the city photo."""
    with pytest.raises(PlanCustomImageNotFound):
        custom_image_service.get_custom_image(plan_id=PLAN_ID)


def test_removing_a_picture_deletes_it_and_can_be_repeated(
    custom_image_service: PlanCustomImageService, custom_image_db: PlanCustomImageDb
) -> None:
    """A second removal is not an error, because the plan already has no picture."""
    custom_image_service.store_custom_image(
        plan_id=PLAN_ID, uploaded_image_bytes=build_png(width_px=100, height_px=100)
    )

    custom_image_service.remove_custom_image(plan_id=PLAN_ID)
    custom_image_service.remove_custom_image(plan_id=PLAN_ID)

    assert custom_image_db.image_bytes is None
    assert custom_image_db.deleted_plan_ids == [PLAN_ID, PLAN_ID]
