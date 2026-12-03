"""Own the mood board of a plan: its references, folders, tags, and what Claude reads of them.

`PlanReferenceService` is the one owner of `planner.plan_reference`,
`planner.plan_reference_image`, and `planner.plan_reference_folder`. A
reference is always a stored copy of a picture: the person's own file, or a
picture the server downloaded from a Pinterest pin, shrunk to at most 2048
pixels on the longer side. The board never shows someone else's address in
place of a picture, and it has no limit on how many references or folders a plan
holds. It serves two callers:

1. The Moodboard tab lists the board (`list_references`, `list_folders`), adds
   an upload (`add_uploaded_reference`), swaps the picture of a reference for a
   new upload (`replace_reference_image`), changes a caption (`update_caption`)
   or the tags (`update_tags`), deletes a reference (`delete_reference`),
   creates, renames, and deletes folders (`add_folder`, `rename_folder`,
   `delete_folder`), saves a drag (`arrange_board`), and the image route reads
   one stored picture (`get_reference_image`).
2. The `get_plan_references` session tool reads the captions, folders, and tags
   (`describe_references_for_claude`), so Claude can use the person's words
   when it proposes shots or gear. Claude cannot see the pictures yet.

Every method takes ids the caller has already checked: the plan comes from a
route that checked the person owns it, or from a session tool bound to its session.
`arrange_board` is the one method that also checks the ids inside its body,
because a body can name a picture or folder of another plan.
"""

from uuid import UUID

from psycopg.types.json import Jsonb

from backend.bin.db_service import DbService
from backend.plan.plan_reference_image import (
    read_image_size,
    shrink_to_longest_side_jpeg,
)
from backend.schemas.plan_reference_models import (
    PlanReference,
    PlanReferenceFolder,
    PlanReferenceImage,
    ReferenceArrangement,
)


class PlanReferenceNotFound(Exception):
    """Raised when a reference id is not a reference of the plan in the URL, or has no stored picture."""


class PlanReferenceFolderNotFound(Exception):
    """Raised when a folder id is not a folder of the plan in the URL."""


class PlanReferenceRejected(Exception):
    """Raised when a change cannot be made to a plan's mood board.

    The route returns this as HTTP 409. It means a drag was saved from a copy of
    the board that no longer matches the stored one.

    Attributes:
        detail: Why the change was refused, written for the screen.
    """

    def __init__(self, detail: str) -> None:
        """Keep the reason the screen shows.

        Args:
            detail: Why the change was refused.
        """
        self.detail = detail
        super().__init__(detail)


class PlanReferenceService:
    """Read and change the mood board of a plan, and describe it for Claude.

    The class is built once in `main.py` with the database connection and
    reused for every request, so a test can replace the database with a fake.
    """

    def __init__(self, *, db_service: DbService) -> None:
        """Keep the database the methods call.

        Args:
            db_service: Runs the `planner.*_plan_reference*` stored functions.
        """
        self._db_service = db_service

    def list_references(self, *, plan_id: UUID) -> list[PlanReference]:
        """Return the plan's references in board order, without any image bytes.

        Args:
            plan_id: The plan whose mood board is read.

        Returns:
            The unsorted references first, then the references of each folder
            in folder order, each group by `sort_position`.
        """
        return self._db_service.call_sp_many(
            sp_name="planner.list_plan_references",
            parameters={"_plan_id": plan_id},
            row_model=PlanReference,
        )

    def add_uploaded_reference(
        self,
        *,
        plan_id: UUID,
        uploaded_image_bytes: bytes,
        caption: str,
        original_file_name: str,
        plan_reference_folder_id: UUID | None = None,
        source_url: str = "",
    ) -> PlanReference:
        """Shrink a picture and put it last in a folder, or unsorted.

        The picture is shrunk before it is stored, so
        `planner.plan_reference_image` only ever holds a JPEG whose longer side
        is at most 2048 pixels, never the original file of several megabytes.
        The size of that JPEG is stored on the reference, so the Moodboard tab
        can lay the tile out before the picture loads. A picture dropped on a
        folder is stored in that folder at once, so it never appears among the
        unsorted pictures first.

        Args:
            plan_id: The plan the reference is added to.
            uploaded_image_bytes: The picture's file: what the browser uploaded,
                or what the server downloaded from a Pinterest pin.
            caption: The person's words about the picture, empty when none.
            original_file_name: The name of the picked file, already cleaned
                by `clean_original_file_name`. It is kept so a later upload
                of a file with the same name can be recognised.
            plan_reference_folder_id: The folder to file the picture in, or
                None to leave it unsorted.
            source_url: The page the picture was saved from, such as a
                Pinterest pin, or an empty string for a file the person
                uploaded. The caller has already checked it.

        Returns:
            The stored reference, which has no image bytes.

        Raises:
            UnreadableImage: The file is not an image Pillow can open.
            PlanReferenceFolderNotFound: The plan has no folder with this id.
        """
        self._require_folder_on_plan(
            plan_id=plan_id, plan_reference_folder_id=plan_reference_folder_id
        )
        shrunk_jpeg_bytes = shrink_to_longest_side_jpeg(
            uploaded_image_bytes=uploaded_image_bytes
        )
        shrunk_image_size = read_image_size(image_bytes=shrunk_jpeg_bytes)
        return self._db_service.call_sp_one(
            sp_name="planner.insert_plan_reference_upload",
            parameters={
                "_plan_id": plan_id,
                "_plan_reference_folder_id": plan_reference_folder_id,
                "_image_bytes": shrunk_jpeg_bytes,
                "_image_width_px": shrunk_image_size.width_px,
                "_image_height_px": shrunk_image_size.height_px,
                "_caption": caption,
                "_original_file_name": original_file_name,
                "_source_url": source_url,
            },
            row_model=PlanReference,
        )

    def replace_reference_image(
        self,
        *,
        plan_id: UUID,
        plan_reference_id: UUID,
        uploaded_image_bytes: bytes,
        original_file_name: str,
    ) -> PlanReference:
        """Swap the picture of a reference for a new upload and keep everything else about it.

        This is what "Replace" does when a picked file has the same name as a
        picture already on the board. The new picture is shrunk the same way as
        a first upload. The reference keeps its caption, tags, folder, and
        place, so the person's notes about the picture are not lost. It needs
        no room on the board, because no reference is added. The reference's
        picture time moves forward, so its `image_url` changes and the browser
        loads the new picture instead of the cached old one.

        Args:
            plan_id: The plan the reference belongs to.
            plan_reference_id: The reference whose picture is replaced.
            uploaded_image_bytes: The file the browser uploaded.
            original_file_name: The name of the picked file, already cleaned
                by `clean_original_file_name`.

        Returns:
            The reference with its new size and picture address, which has no
            image bytes.

        Raises:
            UnreadableImage: The file is not an image Pillow can open.
            PlanReferenceNotFound: The plan has no reference with this id.
        """
        shrunk_jpeg_bytes = shrink_to_longest_side_jpeg(
            uploaded_image_bytes=uploaded_image_bytes
        )
        shrunk_image_size = read_image_size(image_bytes=shrunk_jpeg_bytes)
        replaced_reference = self._db_service.call_sp_one_or_none(
            sp_name="planner.replace_plan_reference_image",
            parameters={
                "_plan_id": plan_id,
                "_plan_reference_id": plan_reference_id,
                "_image_bytes": shrunk_jpeg_bytes,
                "_image_width_px": shrunk_image_size.width_px,
                "_image_height_px": shrunk_image_size.height_px,
                "_original_file_name": original_file_name,
            },
            row_model=PlanReference,
        )
        if replaced_reference is None:
            raise PlanReferenceNotFound
        return replaced_reference

    def update_caption(
        self, *, plan_id: UUID, plan_reference_id: UUID, caption: str
    ) -> PlanReference:
        """Change the caption of one reference of the plan.

        Args:
            plan_id: The plan the reference belongs to. A reference of another
                plan is reported as missing.
            plan_reference_id: The reference to change.
            caption: The new caption, empty to clear it.

        Returns:
            The reference after the change.

        Raises:
            PlanReferenceNotFound: The plan has no reference with this id.
        """
        changed_reference = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_plan_reference_caption",
            parameters={
                "_plan_id": plan_id,
                "_plan_reference_id": plan_reference_id,
                "_caption": caption,
            },
            row_model=PlanReference,
        )
        if changed_reference is None:
            raise PlanReferenceNotFound
        return changed_reference

    def update_tags(
        self, *, plan_id: UUID, plan_reference_id: UUID, tags: list[str]
    ) -> PlanReference:
        """Replace the tags of one reference of the plan.

        The tags arrive already cleaned by `ReferenceTagsChange` (trimmed,
        lowercase, no repeats, at most 8), so this method stores them as they
        are.

        Args:
            plan_id: The plan the reference belongs to. A reference of another
                plan is reported as missing.
            plan_reference_id: The reference to change.
            tags: The new tags, empty to remove every tag.

        Returns:
            The reference after the change.

        Raises:
            PlanReferenceNotFound: The plan has no reference with this id.
        """
        changed_reference = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_plan_reference_tags",
            parameters={
                "_plan_id": plan_id,
                "_plan_reference_id": plan_reference_id,
                "_tags": tags,
            },
            row_model=PlanReference,
        )
        if changed_reference is None:
            raise PlanReferenceNotFound
        return changed_reference

    def list_folders(self, *, plan_id: UUID) -> list[PlanReferenceFolder]:
        """Return the plan's mood board folders, from the top of the board down.

        Args:
            plan_id: The plan whose folders are read.

        Returns:
            The folders by `sort_position`.
        """
        return self._db_service.call_sp_many(
            sp_name="planner.list_plan_reference_folders",
            parameters={"_plan_id": plan_id},
            row_model=PlanReferenceFolder,
        )

    def add_folder(self, *, plan_id: UUID, folder_name: str) -> PlanReferenceFolder:
        """Add an empty folder above the plan's other folders.

        The stored function gives the new folder `sort_position` 1 and moves the
        existing folders down one place, so the new folder is the first one the
        Moodboard tab draws.

        Args:
            plan_id: The plan the folder is added to.
            folder_name: The name the person typed, already trimmed.

        Returns:
            The new folder.
        """
        return self._db_service.call_sp_one(
            sp_name="planner.insert_plan_reference_folder",
            parameters={"_plan_id": plan_id, "_folder_name": folder_name},
            row_model=PlanReferenceFolder,
        )

    def rename_folder(
        self, *, plan_id: UUID, plan_reference_folder_id: UUID, folder_name: str
    ) -> PlanReferenceFolder:
        """Change the name of one folder of the plan.

        Args:
            plan_id: The plan the folder belongs to. A folder of another plan
                is reported as missing.
            plan_reference_folder_id: The folder to rename.
            folder_name: The new name, already trimmed.

        Returns:
            The folder after the change.

        Raises:
            PlanReferenceFolderNotFound: The plan has no folder with this id.
        """
        renamed_folder = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_plan_reference_folder_name",
            parameters={
                "_plan_id": plan_id,
                "_plan_reference_folder_id": plan_reference_folder_id,
                "_folder_name": folder_name,
            },
            row_model=PlanReferenceFolder,
        )
        if renamed_folder is None:
            raise PlanReferenceFolderNotFound
        return renamed_folder

    def delete_folder(self, *, plan_id: UUID, plan_reference_folder_id: UUID) -> None:
        """Delete one folder of the plan together with every picture in it.

        The database removes the pictures in the same statement
        (`ON DELETE CASCADE`), so a folder is never left half deleted.

        Args:
            plan_id: The plan the folder belongs to. A folder of another plan
                is reported as missing.
            plan_reference_folder_id: The folder to delete.

        Raises:
            PlanReferenceFolderNotFound: The plan has no folder with this id.
        """
        deleted_folder = self._db_service.call_sp_one_or_none(
            sp_name="planner.delete_plan_reference_folder",
            parameters={
                "_plan_id": plan_id,
                "_plan_reference_folder_id": plan_reference_folder_id,
            },
            row_model=PlanReferenceFolder,
        )
        if deleted_folder is None:
            raise PlanReferenceFolderNotFound

    def arrange_board(
        self, *, plan_id: UUID, reference_arrangement: ReferenceArrangement
    ) -> list[PlanReference]:
        """Save a drag: the order of the folders and which folder each picture is in.

        The arrangement must name every folder and every picture of the plan
        exactly once (see `_require_arrangement_matches_board`). The stored
        function saves the folders and the pictures in one statement, so the
        board is never left half-moved.

        Args:
            plan_id: The plan whose board is rearranged.
            reference_arrangement: The new order of the folders and of the
                pictures in each group.

        Returns:
            The references in the new board order.

        Raises:
            PlanReferenceRejected: The arrangement is not exactly the stored board.
        """
        stored_folder_ids = {
            folder.plan_reference_folder_id
            for folder in self.list_folders(plan_id=plan_id)
        }
        stored_reference_ids = {
            reference.plan_reference_id
            for reference in self.list_references(plan_id=plan_id)
        }
        _require_arrangement_matches_board(
            reference_arrangement=reference_arrangement,
            stored_folder_ids=stored_folder_ids,
            stored_reference_ids=stored_reference_ids,
        )
        reference_groups_json = [
            reference_group.model_dump(mode="json")
            for reference_group in reference_arrangement.reference_groups
        ]
        self._db_service.call_sp_many(
            sp_name="planner.set_plan_reference_arrangement",
            parameters={
                "_plan_id": plan_id,
                "_folder_ids": reference_arrangement.folder_ids,
                "_reference_groups": Jsonb(obj=reference_groups_json),
            },
            row_model=PlanReference,
        )
        return self.list_references(plan_id=plan_id)

    def delete_reference(self, *, plan_id: UUID, plan_reference_id: UUID) -> None:
        """Remove one reference, and its stored picture, from the plan's board.

        Args:
            plan_id: The plan the reference belongs to. A reference of another
                plan is reported as missing.
            plan_reference_id: The reference to delete.

        Raises:
            PlanReferenceNotFound: The plan has no reference with this id.
        """
        deleted_reference = self._db_service.call_sp_one_or_none(
            sp_name="planner.delete_plan_reference",
            parameters={"_plan_id": plan_id, "_plan_reference_id": plan_reference_id},
            row_model=PlanReference,
        )
        if deleted_reference is None:
            raise PlanReferenceNotFound

    def get_reference_image(
        self, *, plan_id: UUID, plan_reference_id: UUID
    ) -> PlanReferenceImage:
        """Return the stored picture of a reference.

        This is the only method that reads the image bytes, and only the image
        route calls it, so listing a board never carries pictures.

        Args:
            plan_id: The plan the reference belongs to.
            plan_reference_id: The reference whose picture the browser asked for.

        Returns:
            The picture.

        Raises:
            PlanReferenceNotFound: The plan has no such reference.
        """
        reference_image = self._db_service.call_sp_one_or_none(
            sp_name="planner.get_plan_reference_image",
            parameters={"_plan_id": plan_id, "_plan_reference_id": plan_reference_id},
            row_model=PlanReferenceImage,
        )
        if reference_image is None:
            raise PlanReferenceNotFound
        return reference_image

    def describe_references_for_claude(self, *, plan_id: UUID) -> str:
        """Describe the plan's mood board in words, for Claude to read.

        Claude reads this when it proposes shots or gear, so the person's
        captions steer the suggestions. Claude cannot see the pictures yet, so
        the text gives each caption, followed in square brackets by the name of
        the folder the picture is in and its tags when it has them. Folder names
        and tags are words the person chose to group the pictures, so they say
        what a picture is for as a caption does. Ids are left out because
        Claude never passes an id to a tool.

        Args:
            plan_id: The plan whose mood board is described.

        Returns:
            One line per reference, or a sentence saying the board is empty.
        """
        references = self.list_references(plan_id=plan_id)
        if not references:
            return "The mood board has no references yet."
        folder_names_by_id = {
            folder.plan_reference_folder_id: folder.folder_name
            for folder in self.list_folders(plan_id=plan_id)
        }
        reference_lines: list[str] = []
        for reference_number, reference in enumerate(references, start=1):
            caption_text = reference.caption if reference.caption else "(no caption)"
            reference_line = f"{reference_number}. {caption_text}"
            organizer_notes: list[str] = []
            if reference.plan_reference_folder_id is not None:
                folder_name = folder_names_by_id[reference.plan_reference_folder_id]
                organizer_notes.append(f"folder: {folder_name}")
            if reference.tags:
                organizer_notes.append(f"tags: {', '.join(reference.tags)}")
            if organizer_notes:
                reference_line += f" [{'; '.join(organizer_notes)}]"
            reference_lines.append(reference_line)
        return (
            "Mood board references. You cannot see the pictures, only the "
            "person's captions, folders, and tags:\n" + "\n".join(reference_lines)
        )

    def _require_folder_on_plan(
        self, *, plan_id: UUID, plan_reference_folder_id: UUID | None
    ) -> None:
        """Refuse a folder id that is not a folder of the plan; None means unsorted and passes.

        An upload names its folder in the request, so the id can belong to
        another plan or to a folder deleted since the page loaded.

        Raises:
            PlanReferenceFolderNotFound: The plan has no folder with this id.
        """
        if plan_reference_folder_id is None:
            return
        plan_folders = self.list_folders(plan_id=plan_id)
        plan_folder_ids = [
            folder.plan_reference_folder_id for folder in plan_folders
        ]
        if plan_reference_folder_id not in plan_folder_ids:
            raise PlanReferenceFolderNotFound


def _require_arrangement_matches_board(
    *,
    reference_arrangement: ReferenceArrangement,
    stored_folder_ids: set[UUID],
    stored_reference_ids: set[UUID],
) -> None:
    """Refuse an arrangement that is not exactly the board the database holds.

    The Moodboard tab sends the whole board as it should look after a drag. If
    the board was changed in another tab, the copy in this tab is old, and
    saving it would put back a deleted picture's place or drop a new picture
    from its folder. So the arrangement is accepted only when it names every
    stored folder once and every stored picture once, and when each group
    belongs to a stored folder or to the unsorted pictures (a null folder id).

    Args:
        reference_arrangement: The body the drag sent.
        stored_folder_ids: The ids of the plan's folders now.
        stored_reference_ids: The ids of the plan's pictures now.

    Raises:
        PlanReferenceRejected: The arrangement repeats an id, misses one, or
            names an id the plan does not hold.
    """
    board_changed_detail = (
        "The mood board changed since it was loaded, so the move was not saved. "
        "It has been reloaded; try the move again."
    )
    arranged_folder_ids = reference_arrangement.folder_ids
    folders_repeat = len(arranged_folder_ids) != len(set(arranged_folder_ids))
    folders_match = set(arranged_folder_ids) == stored_folder_ids
    if folders_repeat or not folders_match:
        raise PlanReferenceRejected(detail=board_changed_detail)

    group_folder_ids = [
        reference_group.plan_reference_folder_id
        for reference_group in reference_arrangement.reference_groups
    ]
    group_folders_repeat = len(group_folder_ids) != len(set(group_folder_ids))
    group_folder_is_unknown = any(
        group_folder_id is not None and group_folder_id not in stored_folder_ids
        for group_folder_id in group_folder_ids
    )
    if group_folders_repeat or group_folder_is_unknown:
        raise PlanReferenceRejected(detail=board_changed_detail)

    arranged_reference_ids: list[UUID] = []
    for reference_group in reference_arrangement.reference_groups:
        arranged_reference_ids.extend(reference_group.plan_reference_ids)
    references_repeat = len(arranged_reference_ids) != len(set(arranged_reference_ids))
    references_match = set(arranged_reference_ids) == stored_reference_ids
    if references_repeat or not references_match:
        raise PlanReferenceRejected(detail=board_changed_detail)
