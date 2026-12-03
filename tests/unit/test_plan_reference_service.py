"""Checks that `PlanReferenceService` shrinks uploads, organizes the board, and never lists image bytes.

A fake database keeps the references and folders in memory and answers the
`planner.*_plan_reference*` stored functions, so no Postgres is needed. A wrong
rule here would store a full-size phone photo, lose a picture's size, change
another plan's caption, delete the pictures
inside a deleted folder, or save a drag from an out-of-date copy of the board.
"""

import io
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from PIL import Image

from backend.bin.db_service import DbService
from backend.bin.uploaded_image import UnreadableImage
from backend.plan.plan_reference_service import (
    PlanReferenceFolderNotFound,
    PlanReferenceNotFound,
    PlanReferenceRejected,
    PlanReferenceService,
)
from backend.schemas.plan_reference_models import (
    PlanReference,
    PlanReferenceFolder,
    PlanReferenceImage,
    ReferenceArrangement,
    ReferenceGroupArrangement,
)
from tests.unit.stored_function_db_fake import StoredFunctionDbFake

PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a1")
OTHER_PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a2")
NOW = datetime(year=2026, month=10, day=19, hour=12, tzinfo=UTC)
LATER_THAN_NOW = datetime(year=2026, month=10, day=19, hour=13, tzinfo=UTC)


class PlanReferenceDb(StoredFunctionDbFake):
    """Stand-in for `DbService` that keeps references, folders, and pictures in memory.

    Each method is named after the stored function it fakes.
    """

    def __init__(self) -> None:
        """Start with no references, no folders, and no pictures."""
        self.references: list[PlanReference] = []
        self.folders: list[PlanReferenceFolder] = []
        self.image_bytes_by_reference_id: dict[UUID, bytes] = {}

    def _next_sort_position(
        self, *, plan_id: UUID, plan_reference_folder_id: UUID | None = None
    ) -> int:
        """Return one more than the highest position among the plan's pictures in one folder (None is unsorted)."""
        positions = [
            row.sort_position
            for row in self.references
            if row.plan_id == plan_id
            and row.plan_reference_folder_id == plan_reference_folder_id
        ]
        return max(positions, default=0) + 1

    def _folder_position_of(self, *, plan_reference_folder_id: UUID | None) -> int:
        """Return a folder's place on the board, with 0 for the unsorted pictures."""
        for folder in self.folders:
            if folder.plan_reference_folder_id == plan_reference_folder_id:
                return folder.sort_position
        return 0

    def list_plan_references(self, *, plan_id: UUID) -> list[PlanReference]:
        """Return the plan's references: unsorted first, then folder by folder."""
        plan_references = [row for row in self.references if row.plan_id == plan_id]
        return sorted(
            plan_references,
            key=lambda row: (
                self._folder_position_of(
                    plan_reference_folder_id=row.plan_reference_folder_id
                ),
                row.sort_position,
            ),
        )

    def insert_plan_reference_upload(
        self,
        *,
        plan_id: UUID,
        plan_reference_folder_id: UUID | None,
        image_bytes: bytes,
        image_width_px: int,
        image_height_px: int,
        caption: str,
        original_file_name: str,
        source_url: str,
    ) -> PlanReference:
        """Store an uploaded reference and its picture, and return the reference."""
        stored_reference = PlanReference(
            plan_reference_id=uuid4(),
            plan_id=plan_id,
            plan_reference_folder_id=plan_reference_folder_id,
            caption=caption,
            tags=[],
            original_file_name=original_file_name,
            source_url=source_url,
            image_width_px=image_width_px,
            image_height_px=image_height_px,
            sort_position=self._next_sort_position(
                plan_id=plan_id, plan_reference_folder_id=plan_reference_folder_id
            ),
            image_stored_at=NOW,
            created_at=NOW,
            updated_at=NOW,
        )
        self.references.append(stored_reference)
        self.image_bytes_by_reference_id[stored_reference.plan_reference_id] = image_bytes
        return stored_reference

    def replace_plan_reference_image(
        self,
        *,
        plan_id: UUID,
        plan_reference_id: UUID,
        image_bytes: bytes,
        image_width_px: int,
        image_height_px: int,
        original_file_name: str,
    ) -> PlanReference | None:
        """Swap the picture of one reference of the plan, or return None when there is none.

        Like the stored function, it keeps the caption, tags, folder, and place,
        and moves `image_stored_at` forward to `LATER_THAN_NOW`.
        """
        for index, stored_reference in enumerate(self.references):
            matches = (
                stored_reference.plan_id == plan_id
                and stored_reference.plan_reference_id == plan_reference_id
            )
            if matches:
                replaced_reference = stored_reference.model_copy(
                    update={
                        "image_width_px": image_width_px,
                        "image_height_px": image_height_px,
                        "original_file_name": original_file_name,
                        "image_stored_at": LATER_THAN_NOW,
                    }
                )
                self.references[index] = replaced_reference
                self.image_bytes_by_reference_id[plan_reference_id] = image_bytes
                return replaced_reference
        return None

    def update_plan_reference_tags(
        self, *, plan_id: UUID, plan_reference_id: UUID, tags: list[str]
    ) -> PlanReference | None:
        """Replace the tags of one reference of the plan, or return None when there is none."""
        for index, stored_reference in enumerate(self.references):
            matches = (
                stored_reference.plan_id == plan_id
                and stored_reference.plan_reference_id == plan_reference_id
            )
            if matches:
                changed_reference = stored_reference.model_copy(update={"tags": tags})
                self.references[index] = changed_reference
                return changed_reference
        return None

    def list_plan_reference_folders(self, *, plan_id: UUID) -> list[PlanReferenceFolder]:
        """Return the plan's folders in board order."""
        plan_folders = [row for row in self.folders if row.plan_id == plan_id]
        return sorted(plan_folders, key=lambda row: row.sort_position)

    def insert_plan_reference_folder(
        self, *, plan_id: UUID, folder_name: str
    ) -> PlanReferenceFolder:
        """Store a folder at the top of the plan's folders and return it."""
        for index, stored_folder in enumerate(self.folders):
            if stored_folder.plan_id == plan_id:
                self.folders[index] = stored_folder.model_copy(
                    update={"sort_position": stored_folder.sort_position + 1}
                )
        new_folder = PlanReferenceFolder(
            plan_reference_folder_id=uuid4(),
            plan_id=plan_id,
            folder_name=folder_name,
            sort_position=1,
            created_at=NOW,
            updated_at=NOW,
        )
        self.folders.append(new_folder)
        return new_folder

    def update_plan_reference_folder_name(
        self, *, plan_id: UUID, plan_reference_folder_id: UUID, folder_name: str
    ) -> PlanReferenceFolder | None:
        """Rename one folder of the plan, or return None when there is none."""
        for index, stored_folder in enumerate(self.folders):
            matches = (
                stored_folder.plan_id == plan_id
                and stored_folder.plan_reference_folder_id == plan_reference_folder_id
            )
            if matches:
                renamed_folder = stored_folder.model_copy(
                    update={"folder_name": folder_name}
                )
                self.folders[index] = renamed_folder
                return renamed_folder
        return None

    def delete_plan_reference_folder(
        self, *, plan_id: UUID, plan_reference_folder_id: UUID
    ) -> PlanReferenceFolder | None:
        """Delete a folder and make its pictures unsorted, last among the unsorted ones."""
        for stored_folder in self.folders:
            matches = (
                stored_folder.plan_id == plan_id
                and stored_folder.plan_reference_folder_id == plan_reference_folder_id
            )
            if not matches:
                continue
            pictures_in_folder = sorted(
                (
                    row
                    for row in self.references
                    if row.plan_reference_folder_id == plan_reference_folder_id
                ),
                key=lambda row: row.sort_position,
            )
            next_position = self._next_sort_position(plan_id=plan_id)
            for picture in pictures_in_folder:
                index = self.references.index(picture)
                self.references[index] = picture.model_copy(
                    update={
                        "plan_reference_folder_id": None,
                        "sort_position": next_position,
                    }
                )
                next_position += 1
            self.folders.remove(stored_folder)
            return stored_folder
        return None

    def set_plan_reference_arrangement(
        self,
        *,
        plan_id: UUID,
        folder_ids: list[UUID],
        reference_groups: list[dict[str, Any]],
    ) -> list[PlanReference]:
        """Apply a folder order and the groups of pictures the way the stored function does."""
        for index, stored_folder in enumerate(self.folders):
            if stored_folder.plan_id == plan_id and stored_folder.plan_reference_folder_id in folder_ids:
                new_position = folder_ids.index(stored_folder.plan_reference_folder_id) + 1
                self.folders[index] = stored_folder.model_copy(
                    update={"sort_position": new_position}
                )
        moved_references: list[PlanReference] = []
        for reference_group in reference_groups:
            folder_id_text = reference_group["plan_reference_folder_id"]
            group_folder_id = None if folder_id_text is None else UUID(folder_id_text)
            for place_in_group, reference_id_text in enumerate(
                reference_group["plan_reference_ids"], start=1
            ):
                reference_id = UUID(reference_id_text)
                for index, stored_reference in enumerate(self.references):
                    if stored_reference.plan_reference_id == reference_id:
                        moved_reference = stored_reference.model_copy(
                            update={
                                "plan_reference_folder_id": group_folder_id,
                                "sort_position": place_in_group,
                            }
                        )
                        self.references[index] = moved_reference
                        moved_references.append(moved_reference)
        return moved_references

    def update_plan_reference_caption(
        self, *, plan_id: UUID, plan_reference_id: UUID, caption: str
    ) -> PlanReference | None:
        """Change one reference of the plan, or return None when there is none."""
        for index, stored_reference in enumerate(self.references):
            matches = (
                stored_reference.plan_id == plan_id
                and stored_reference.plan_reference_id == plan_reference_id
            )
            if matches:
                changed_reference = stored_reference.model_copy(update={"caption": caption})
                self.references[index] = changed_reference
                return changed_reference
        return None

    def delete_plan_reference(
        self, *, plan_id: UUID, plan_reference_id: UUID
    ) -> PlanReference | None:
        """Delete one reference of the plan and its picture, or return None when there is none."""
        for stored_reference in self.references:
            matches = (
                stored_reference.plan_id == plan_id
                and stored_reference.plan_reference_id == plan_reference_id
            )
            if matches:
                self.references.remove(stored_reference)
                self.image_bytes_by_reference_id.pop(plan_reference_id, None)
                return stored_reference
        return None

    def get_plan_reference_image(
        self, *, plan_id: UUID, plan_reference_id: UUID
    ) -> PlanReferenceImage | None:
        """Return the picture of one reference of the plan, or None when the plan has no such reference."""
        owns_reference = any(
            row.plan_id == plan_id and row.plan_reference_id == plan_reference_id
            for row in self.references
        )
        image_bytes = self.image_bytes_by_reference_id.get(plan_reference_id)
        if not owns_reference or image_bytes is None:
            return None
        return PlanReferenceImage(
            plan_reference_id=plan_reference_id, image_bytes=image_bytes, updated_at=NOW
        )


@pytest.fixture(name="reference_db")
def reference_db_fixture() -> PlanReferenceDb:
    """Return an empty fake database."""
    return PlanReferenceDb()


@pytest.fixture(name="reference_service")
def reference_service_fixture(reference_db: PlanReferenceDb) -> PlanReferenceService:
    """Return the service over the fake database."""
    return PlanReferenceService(db_service=cast(DbService, reference_db))


def _small_png_bytes() -> bytes:
    """Draw a 10 by 10 picture and return it as PNG file bytes, for tests that add many."""
    small_image = Image.new(mode="RGB", size=(10, 10), color=(30, 90, 160))
    png_buffer = io.BytesIO()
    small_image.save(fp=png_buffer, format="PNG")
    return png_buffer.getvalue()


def _large_png_bytes() -> bytes:
    """Draw a 4000 by 1000 picture and return it as PNG file bytes."""
    large_image = Image.new(mode="RGB", size=(4000, 1000), color=(30, 90, 160))
    png_buffer = io.BytesIO()
    large_image.save(fp=png_buffer, format="PNG")
    return png_buffer.getvalue()


def _add_small_upload(
    *,
    reference_service: PlanReferenceService,
    plan_id: UUID = PLAN_ID,
    caption: str = "",
    original_file_name: str = "look.png",
) -> PlanReference:
    """Add one small uploaded picture to the plan's board and return the reference."""
    return reference_service.add_uploaded_reference(
        plan_id=plan_id, uploaded_image_bytes=_small_png_bytes(), caption=caption, original_file_name=original_file_name
    )


def test_an_upload_is_shrunk_before_it_is_stored(
    reference_service: PlanReferenceService, reference_db: PlanReferenceDb
) -> None:
    """The stored bytes are the 2048-pixel JPEG, not the original file."""
    stored_reference = reference_service.add_uploaded_reference(
        plan_id=PLAN_ID, uploaded_image_bytes=_large_png_bytes(), caption="golden hour", original_file_name="look.png"
    )

    stored_bytes = reference_db.image_bytes_by_reference_id[stored_reference.plan_reference_id]
    stored_image = Image.open(fp=io.BytesIO(stored_bytes))
    assert stored_image.format == "JPEG"
    assert stored_image.size == (2048, 512)


def test_an_upload_has_an_image_url_with_the_plan_the_reference_and_a_version(
    reference_service: PlanReferenceService,
) -> None:
    """The browser loads the picture from the image route, and a new version busts the cache."""
    stored_reference = reference_service.add_uploaded_reference(
        plan_id=PLAN_ID, uploaded_image_bytes=_large_png_bytes(), caption="", original_file_name="look.png"
    )

    expected_version_ms = int(NOW.timestamp() * 1000)
    assert stored_reference.image_url == (
        f"/api/plans/{PLAN_ID}/references/{stored_reference.plan_reference_id}"
        f"/image?v={expected_version_ms}"
    )


def test_a_file_that_is_not_an_image_stores_nothing(
    reference_service: PlanReferenceService, reference_db: PlanReferenceDb
) -> None:
    """The route answers 422 and the board is unchanged."""
    with pytest.raises(UnreadableImage):
        reference_service.add_uploaded_reference(
            plan_id=PLAN_ID, uploaded_image_bytes=b"not an image", caption="", original_file_name="look.png"
        )

    assert reference_db.references == []


def test_a_board_holds_any_number_of_references(
    reference_service: PlanReferenceService,
) -> None:
    """The board has no limit on references, so saving many pins from Pinterest never fails on count."""
    for _ in range(45):
        _add_small_upload(reference_service=reference_service)

    assert len(reference_service.list_references(plan_id=PLAN_ID)) == 45


def test_a_reference_saved_from_a_page_keeps_that_page_as_its_source(
    reference_service: PlanReferenceService,
) -> None:
    """The details dialog links back to the page, so the stored row must carry it; an upload has none."""
    saved_reference = reference_service.add_uploaded_reference(
        plan_id=PLAN_ID,
        uploaded_image_bytes=_small_png_bytes(),
        caption="",
        original_file_name="look.png",
        source_url="https://www.pinterest.com/pin/123/",
    )
    uploaded_reference = _add_small_upload(reference_service=reference_service)

    assert saved_reference.source_url == "https://www.pinterest.com/pin/123/"
    assert uploaded_reference.source_url == ""


def test_references_are_listed_in_board_order(
    reference_service: PlanReferenceService,
) -> None:
    """A new reference goes last."""
    for caption in ("first", "second"):
        _add_small_upload(reference_service=reference_service, caption=caption)

    listed_references = reference_service.list_references(plan_id=PLAN_ID)

    assert [row.caption for row in listed_references] == ["first", "second"]


def test_a_caption_can_be_changed_and_cleared(
    reference_service: PlanReferenceService,
) -> None:
    """The Moodboard tab edits a caption in place, and an empty string clears it."""
    stored_reference = _add_small_upload(reference_service=reference_service, caption="a")

    changed_reference = reference_service.update_caption(
        plan_id=PLAN_ID, plan_reference_id=stored_reference.plan_reference_id, caption="b"
    )
    cleared_reference = reference_service.update_caption(
        plan_id=PLAN_ID, plan_reference_id=stored_reference.plan_reference_id, caption=""
    )

    assert changed_reference.caption == "b"
    assert cleared_reference.caption == ""


def test_a_caption_change_on_another_plans_reference_is_reported_as_missing(
    reference_service: PlanReferenceService,
) -> None:
    """A reference id from plan A in plan B's URL changes nothing."""
    stored_reference = _add_small_upload(reference_service=reference_service)

    with pytest.raises(PlanReferenceNotFound):
        reference_service.update_caption(
            plan_id=OTHER_PLAN_ID,
            plan_reference_id=stored_reference.plan_reference_id,
            caption="x",
        )


def test_deleting_a_reference_removes_it_and_its_picture(
    reference_service: PlanReferenceService, reference_db: PlanReferenceDb
) -> None:
    """The board and the stored bytes both lose the reference."""
    stored_reference = reference_service.add_uploaded_reference(
        plan_id=PLAN_ID, uploaded_image_bytes=_large_png_bytes(), caption="", original_file_name="look.png"
    )

    reference_service.delete_reference(
        plan_id=PLAN_ID, plan_reference_id=stored_reference.plan_reference_id
    )

    assert reference_db.references == []
    assert reference_db.image_bytes_by_reference_id == {}


def test_deleting_a_missing_reference_raises_not_found(
    reference_service: PlanReferenceService,
) -> None:
    """The route answers 404."""
    with pytest.raises(PlanReferenceNotFound):
        reference_service.delete_reference(plan_id=PLAN_ID, plan_reference_id=uuid4())


def test_the_image_of_another_plans_reference_is_not_found(
    reference_service: PlanReferenceService,
) -> None:
    """The plan in the URL must own the reference."""
    stored_reference = reference_service.add_uploaded_reference(
        plan_id=PLAN_ID, uploaded_image_bytes=_large_png_bytes(), caption="", original_file_name="look.png"
    )

    with pytest.raises(PlanReferenceNotFound):
        reference_service.get_reference_image(
            plan_id=OTHER_PLAN_ID, plan_reference_id=stored_reference.plan_reference_id
        )


def test_the_stored_picture_is_returned(
    reference_service: PlanReferenceService,
) -> None:
    """The image route reads the shrunk JPEG."""
    stored_reference = reference_service.add_uploaded_reference(
        plan_id=PLAN_ID, uploaded_image_bytes=_large_png_bytes(), caption="", original_file_name="look.png"
    )

    reference_image = reference_service.get_reference_image(
        plan_id=PLAN_ID, plan_reference_id=stored_reference.plan_reference_id
    )

    assert Image.open(fp=io.BytesIO(reference_image.image_bytes)).size == (2048, 512)


def test_claude_reads_captions_but_never_ids(
    reference_service: PlanReferenceService,
) -> None:
    """The description says Claude cannot see the pictures, and lists each caption."""
    captioned_reference = _add_small_upload(
        reference_service=reference_service, caption="rim light on wet street"
    )
    _add_small_upload(reference_service=reference_service)

    description_text = reference_service.describe_references_for_claude(plan_id=PLAN_ID)

    assert "You cannot see the pictures" in description_text
    assert "1. rim light on wet street" in description_text
    assert "2. (no caption)" in description_text
    assert str(captioned_reference.plan_reference_id) not in description_text


def test_claude_is_told_when_the_board_is_empty(
    reference_service: PlanReferenceService,
) -> None:
    """An empty board is a sentence, not an empty string."""
    assert (
        reference_service.describe_references_for_claude(plan_id=PLAN_ID)
        == "The mood board has no references yet."
    )


def test_an_upload_stores_the_size_of_the_shrunk_picture(
    reference_service: PlanReferenceService,
) -> None:
    """The tab lays a tile out from this size before the picture loads, so it is the stored JPEG's size and not the original's."""
    stored_reference = reference_service.add_uploaded_reference(
        plan_id=PLAN_ID, uploaded_image_bytes=_large_png_bytes(), caption="", original_file_name="look.png"
    )

    assert stored_reference.image_width_px == 2048
    assert stored_reference.image_height_px == 512


def test_a_new_upload_is_unsorted_and_has_no_tags(
    reference_service: PlanReferenceService,
) -> None:
    """Pictures start outside every folder, so a new upload never lands in a folder by accident."""
    stored_reference = _add_small_upload(reference_service=reference_service)

    assert stored_reference.plan_reference_folder_id is None
    assert stored_reference.tags == []


def test_an_upload_dropped_on_a_folder_is_stored_last_in_that_folder(
    reference_service: PlanReferenceService,
) -> None:
    """The picture never appears among the unsorted ones, and it goes after the folder's pictures."""
    light_folder = reference_service.add_folder(plan_id=PLAN_ID, folder_name="Light")
    first_reference = reference_service.add_uploaded_reference(
        plan_id=PLAN_ID,
        uploaded_image_bytes=_small_png_bytes(),
        caption="",
        original_file_name="look.png",
        plan_reference_folder_id=light_folder.plan_reference_folder_id,
    )
    second_reference = reference_service.add_uploaded_reference(
        plan_id=PLAN_ID,
        uploaded_image_bytes=_small_png_bytes(),
        caption="",
        original_file_name="look.png",
        plan_reference_folder_id=light_folder.plan_reference_folder_id,
    )

    assert first_reference.plan_reference_folder_id == light_folder.plan_reference_folder_id
    assert second_reference.plan_reference_folder_id == light_folder.plan_reference_folder_id
    assert second_reference.sort_position == first_reference.sort_position + 1


def test_an_upload_naming_a_folder_of_another_plan_is_refused_and_stores_nothing(
    reference_service: PlanReferenceService, reference_db: PlanReferenceDb
) -> None:
    """A folder id in the request can belong to another plan, which the route reports as 404."""
    other_plans_folder = reference_service.add_folder(
        plan_id=OTHER_PLAN_ID, folder_name="Light"
    )

    with pytest.raises(PlanReferenceFolderNotFound):
        reference_service.add_uploaded_reference(
            plan_id=PLAN_ID,
            uploaded_image_bytes=_small_png_bytes(),
            caption="",
            original_file_name="look.png",
            plan_reference_folder_id=other_plans_folder.plan_reference_folder_id,
        )

    assert reference_db.references == []


def test_tags_are_replaced_and_can_be_cleared(
    reference_service: PlanReferenceService,
) -> None:
    """The tag editor sends the whole list each time, and an empty list removes every tag."""
    stored_reference = _add_small_upload(reference_service=reference_service)

    tagged_reference = reference_service.update_tags(
        plan_id=PLAN_ID,
        plan_reference_id=stored_reference.plan_reference_id,
        tags=["golden hour", "pose"],
    )
    cleared_reference = reference_service.update_tags(
        plan_id=PLAN_ID, plan_reference_id=stored_reference.plan_reference_id, tags=[]
    )

    assert tagged_reference.tags == ["golden hour", "pose"]
    assert cleared_reference.tags == []


def test_a_tag_change_on_another_plans_reference_is_reported_as_missing(
    reference_service: PlanReferenceService,
) -> None:
    """A reference id from plan A in plan B's URL changes nothing."""
    stored_reference = _add_small_upload(reference_service=reference_service)

    with pytest.raises(PlanReferenceNotFound):
        reference_service.update_tags(
            plan_id=OTHER_PLAN_ID,
            plan_reference_id=stored_reference.plan_reference_id,
            tags=["x"],
        )


def test_a_new_folder_is_listed_above_the_folders_already_there(
    reference_service: PlanReferenceService,
) -> None:
    """A new folder goes to the top of the board."""
    for folder_name in ("Light", "Poses"):
        reference_service.add_folder(plan_id=PLAN_ID, folder_name=folder_name)

    listed_folders = reference_service.list_folders(plan_id=PLAN_ID)

    assert [folder.folder_name for folder in listed_folders] == ["Poses", "Light"]
    assert [folder.sort_position for folder in listed_folders] == [1, 2]


def test_a_plan_holds_any_number_of_folders(
    reference_service: PlanReferenceService,
) -> None:
    """There is no limit on folders, so filing pins from Pinterest never fails on count."""
    for folder_number in range(25):
        reference_service.add_folder(plan_id=PLAN_ID, folder_name=f"Folder {folder_number}")

    assert len(reference_service.list_folders(plan_id=PLAN_ID)) == 25


def test_a_folder_can_be_renamed(reference_service: PlanReferenceService) -> None:
    """The folder heading renames in place."""
    folder = reference_service.add_folder(plan_id=PLAN_ID, folder_name="Light")

    renamed_folder = reference_service.rename_folder(
        plan_id=PLAN_ID,
        plan_reference_folder_id=folder.plan_reference_folder_id,
        folder_name="Window light",
    )

    assert renamed_folder.folder_name == "Window light"


def test_renaming_a_folder_of_another_plan_is_reported_as_missing(
    reference_service: PlanReferenceService,
) -> None:
    """A folder id from plan A in plan B's URL changes nothing."""
    folder = reference_service.add_folder(plan_id=PLAN_ID, folder_name="Light")

    with pytest.raises(PlanReferenceFolderNotFound):
        reference_service.rename_folder(
            plan_id=OTHER_PLAN_ID,
            plan_reference_folder_id=folder.plan_reference_folder_id,
            folder_name="x",
        )


def test_deleting_a_folder_keeps_its_pictures_as_unsorted(
    reference_service: PlanReferenceService,
) -> None:
    """Only the grouping is removed, and the moved pictures go after the pictures that were already unsorted."""
    folder = reference_service.add_folder(plan_id=PLAN_ID, folder_name="Light")
    stays_unsorted = _add_small_upload(reference_service=reference_service, caption="stays")
    filed_picture = _add_small_upload(reference_service=reference_service, caption="filed")
    reference_service.arrange_board(
        plan_id=PLAN_ID,
        reference_arrangement=_arrangement(
            folder_ids=[folder.plan_reference_folder_id],
            unsorted=[stays_unsorted],
            folders={folder.plan_reference_folder_id: [filed_picture]},
        ),
    )

    reference_service.delete_folder(
        plan_id=PLAN_ID, plan_reference_folder_id=folder.plan_reference_folder_id
    )

    listed_references = reference_service.list_references(plan_id=PLAN_ID)
    assert [row.caption for row in listed_references] == ["stays", "filed"]
    assert all(row.plan_reference_folder_id is None for row in listed_references)
    assert reference_service.list_folders(plan_id=PLAN_ID) == []


def test_deleting_a_missing_folder_raises_not_found(
    reference_service: PlanReferenceService,
) -> None:
    """The route answers 404."""
    with pytest.raises(PlanReferenceFolderNotFound):
        reference_service.delete_folder(plan_id=PLAN_ID, plan_reference_folder_id=uuid4())


def _arrangement(
    *,
    folder_ids: list[UUID],
    unsorted: list[PlanReference],
    folders: dict[UUID, list[PlanReference]],
) -> ReferenceArrangement:
    """Build the body a drag sends: the folder order, the unsorted pictures, and each folder's pictures."""
    reference_groups = [
        ReferenceGroupArrangement(
            plan_reference_folder_id=None,
            plan_reference_ids=[row.plan_reference_id for row in unsorted],
        )
    ]
    for folder_id, folder_references in folders.items():
        reference_groups.append(
            ReferenceGroupArrangement(
                plan_reference_folder_id=folder_id,
                plan_reference_ids=[row.plan_reference_id for row in folder_references],
            )
        )
    return ReferenceArrangement(folder_ids=folder_ids, reference_groups=reference_groups)


def test_a_drag_moves_a_picture_into_a_folder_and_reorders_the_folders(
    reference_service: PlanReferenceService,
) -> None:
    """The saved board follows the arrangement: folder order, each picture's folder, and its place in the folder."""
    light_folder = reference_service.add_folder(plan_id=PLAN_ID, folder_name="Light")
    poses_folder = reference_service.add_folder(plan_id=PLAN_ID, folder_name="Poses")
    first_picture = _add_small_upload(reference_service=reference_service, caption="first")
    second_picture = _add_small_upload(reference_service=reference_service, caption="second")
    third_picture = _add_small_upload(reference_service=reference_service, caption="third")

    arranged_references = reference_service.arrange_board(
        plan_id=PLAN_ID,
        reference_arrangement=_arrangement(
            folder_ids=[poses_folder.plan_reference_folder_id, light_folder.plan_reference_folder_id],
            unsorted=[first_picture],
            folders={
                poses_folder.plan_reference_folder_id: [third_picture, second_picture],
                light_folder.plan_reference_folder_id: [],
            },
        ),
    )

    assert [row.caption for row in arranged_references] == ["first", "third", "second"]
    assert [row.plan_reference_folder_id for row in arranged_references] == [
        None,
        poses_folder.plan_reference_folder_id,
        poses_folder.plan_reference_folder_id,
    ]
    folder_names_in_order = [
        folder.folder_name for folder in reference_service.list_folders(plan_id=PLAN_ID)
    ]
    assert folder_names_in_order == ["Poses", "Light"]


def test_a_drag_that_leaves_out_a_picture_is_refused(
    reference_service: PlanReferenceService, reference_db: PlanReferenceDb
) -> None:
    """A copy of the board from before a new upload must not be saved over the stored board."""
    first_picture = _add_small_upload(reference_service=reference_service)
    _add_small_upload(reference_service=reference_service)
    stored_positions_before = [row.sort_position for row in reference_db.references]

    with pytest.raises(PlanReferenceRejected, match="changed since it was loaded"):
        reference_service.arrange_board(
            plan_id=PLAN_ID,
            reference_arrangement=_arrangement(
                folder_ids=[], unsorted=[first_picture], folders={}
            ),
        )

    assert [row.sort_position for row in reference_db.references] == stored_positions_before


def test_a_drag_that_names_a_picture_twice_is_refused(
    reference_service: PlanReferenceService,
) -> None:
    """A picture is in one group, so a repeated id is a wrong body."""
    only_picture = _add_small_upload(reference_service=reference_service)

    with pytest.raises(PlanReferenceRejected):
        reference_service.arrange_board(
            plan_id=PLAN_ID,
            reference_arrangement=_arrangement(
                folder_ids=[], unsorted=[only_picture, only_picture], folders={}
            ),
        )


def test_a_drag_that_names_a_folder_of_another_plan_is_refused(
    reference_service: PlanReferenceService,
) -> None:
    """A folder id that the plan does not hold cannot become a picture's folder."""
    only_picture = _add_small_upload(reference_service=reference_service)
    other_plans_folder = reference_service.add_folder(
        plan_id=OTHER_PLAN_ID, folder_name="Not yours"
    )

    with pytest.raises(PlanReferenceRejected):
        reference_service.arrange_board(
            plan_id=PLAN_ID,
            reference_arrangement=_arrangement(
                folder_ids=[],
                unsorted=[],
                folders={other_plans_folder.plan_reference_folder_id: [only_picture]},
            ),
        )


def test_a_drag_that_leaves_out_a_folder_is_refused(
    reference_service: PlanReferenceService,
) -> None:
    """A folder created in another tab is missing from an old copy, and saving it would hide that folder's place."""
    reference_service.add_folder(plan_id=PLAN_ID, folder_name="Light")

    with pytest.raises(PlanReferenceRejected):
        reference_service.arrange_board(
            plan_id=PLAN_ID,
            reference_arrangement=_arrangement(folder_ids=[], unsorted=[], folders={}),
        )


def test_claude_reads_the_folder_and_tags_of_a_picture(
    reference_service: PlanReferenceService,
) -> None:
    """Folder names and tags say what a picture is for, so they follow the caption in square brackets."""
    light_folder = reference_service.add_folder(plan_id=PLAN_ID, folder_name="Light")
    filed_picture = _add_small_upload(
        reference_service=reference_service, caption="rim light"
    )
    reference_service.update_tags(
        plan_id=PLAN_ID,
        plan_reference_id=filed_picture.plan_reference_id,
        tags=["night", "wet street"],
    )
    reference_service.arrange_board(
        plan_id=PLAN_ID,
        reference_arrangement=_arrangement(
            folder_ids=[light_folder.plan_reference_folder_id],
            unsorted=[],
            folders={light_folder.plan_reference_folder_id: [filed_picture]},
        ),
    )

    description_text = reference_service.describe_references_for_claude(plan_id=PLAN_ID)

    assert "1. rim light [folder: Light; tags: night, wet street]" in description_text
    assert str(light_folder.plan_reference_folder_id) not in description_text


def test_an_upload_keeps_the_name_of_the_picked_file(
    reference_service: PlanReferenceService,
) -> None:
    """The name is what the Moodboard tab compares with later picks to find a second copy."""
    stored_reference = _add_small_upload(
        reference_service=reference_service, original_file_name="IMG_4021.jpg"
    )

    assert stored_reference.original_file_name == "IMG_4021.jpg"


def test_replacing_a_picture_keeps_the_caption_tags_folder_and_place(
    reference_service: PlanReferenceService,
) -> None:
    """The person's notes about a picture stay when only its pixels change."""
    light_folder = reference_service.add_folder(plan_id=PLAN_ID, folder_name="Light")
    original_reference = reference_service.add_uploaded_reference(
        plan_id=PLAN_ID,
        uploaded_image_bytes=_small_png_bytes(),
        caption="rim light",
        original_file_name="IMG_4021.jpg",
        plan_reference_folder_id=light_folder.plan_reference_folder_id,
    )
    reference_service.update_tags(
        plan_id=PLAN_ID,
        plan_reference_id=original_reference.plan_reference_id,
        tags=["night"],
    )

    replaced_reference = reference_service.replace_reference_image(
        plan_id=PLAN_ID,
        plan_reference_id=original_reference.plan_reference_id,
        uploaded_image_bytes=_large_png_bytes(),
        original_file_name="IMG_4021.jpg",
    )

    assert replaced_reference.plan_reference_id == original_reference.plan_reference_id
    assert replaced_reference.caption == "rim light"
    assert replaced_reference.tags == ["night"]
    assert replaced_reference.plan_reference_folder_id == light_folder.plan_reference_folder_id
    assert replaced_reference.sort_position == original_reference.sort_position


def test_replacing_a_picture_stores_the_new_shrunk_picture_and_its_size(
    reference_service: PlanReferenceService, reference_db: PlanReferenceDb
) -> None:
    """The replacement is shrunk like a first upload, and the stored size describes the new picture."""
    original_reference = _add_small_upload(reference_service=reference_service)

    replaced_reference = reference_service.replace_reference_image(
        plan_id=PLAN_ID,
        plan_reference_id=original_reference.plan_reference_id,
        uploaded_image_bytes=_large_png_bytes(),
        original_file_name="look.png",
    )

    stored_bytes = reference_db.image_bytes_by_reference_id[original_reference.plan_reference_id]
    assert Image.open(fp=io.BytesIO(stored_bytes)).size == (2048, 512)
    assert replaced_reference.image_width_px == 2048
    assert replaced_reference.image_height_px == 512


def test_replacing_a_picture_gives_it_a_new_image_url(
    reference_service: PlanReferenceService,
) -> None:
    """The picture route is cached for a year, so a replaced picture needs a different URL."""
    original_reference = _add_small_upload(reference_service=reference_service)

    replaced_reference = reference_service.replace_reference_image(
        plan_id=PLAN_ID,
        plan_reference_id=original_reference.plan_reference_id,
        uploaded_image_bytes=_small_png_bytes(),
        original_file_name="look.png",
    )

    assert replaced_reference.image_url != original_reference.image_url


def test_replacing_the_picture_of_another_plans_reference_is_reported_as_missing(
    reference_service: PlanReferenceService, reference_db: PlanReferenceDb
) -> None:
    """A reference id from plan A in plan B's URL changes nothing."""
    stored_reference = _add_small_upload(reference_service=reference_service)
    bytes_before = reference_db.image_bytes_by_reference_id[stored_reference.plan_reference_id]

    with pytest.raises(PlanReferenceNotFound):
        reference_service.replace_reference_image(
            plan_id=OTHER_PLAN_ID,
            plan_reference_id=stored_reference.plan_reference_id,
            uploaded_image_bytes=_large_png_bytes(),
            original_file_name="look.png",
        )

    assert reference_db.image_bytes_by_reference_id[stored_reference.plan_reference_id] == bytes_before


def test_replacing_with_a_file_that_is_not_an_image_changes_nothing(
    reference_service: PlanReferenceService, reference_db: PlanReferenceDb
) -> None:
    """The old picture stays when the new file cannot be read."""
    stored_reference = _add_small_upload(reference_service=reference_service)
    bytes_before = reference_db.image_bytes_by_reference_id[stored_reference.plan_reference_id]

    with pytest.raises(UnreadableImage):
        reference_service.replace_reference_image(
            plan_id=PLAN_ID,
            plan_reference_id=stored_reference.plan_reference_id,
            uploaded_image_bytes=b"not an image",
            original_file_name="look.png",
        )

    assert reference_db.image_bytes_by_reference_id[stored_reference.plan_reference_id] == bytes_before
