"""Shared models for a plan's mood board: the stored rows and the request bodies.

These are pure Pydantic models with no I/O. `PlanReference` is one row of
`planner.plan_reference`, with the address the browser loads the picture from.
`PlanReferenceFolder` is one row of `planner.plan_reference_folder`. The other
models are the bodies the Moodboard tab sends: a caption change, a tag change, a
folder name, and the arrangement a drag produces. A reference is always an
upload: the app stores the person's own file in `planner.plan_reference_image`
and accepts no image links.
"""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    StringConstraints,
    computed_field,
)

REFERENCE_CAPTION_MAX_LENGTH = 300
FOLDER_NAME_MAX_LENGTH = 60
TAG_MAX_LENGTH = 24
MAXIMUM_TAGS_PER_REFERENCE = 8
ORIGINAL_FILE_NAME_MAX_LENGTH = 255

ReferenceCaption = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=REFERENCE_CAPTION_MAX_LENGTH),
]

FolderName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=FOLDER_NAME_MAX_LENGTH
    ),
]


def clean_reference_tags(*, typed_tags: list[str]) -> list[str]:
    """Turn the tags a person typed into the tags the board stores.

    Each tag is trimmed, written in lowercase, and stripped of a leading `#`,
    and runs of spaces inside it become one space. A tag that is empty after
    that is dropped, and a tag that repeats an earlier one is dropped, so
    "Golden Hour" and "golden  hour" are one tag. Storing one spelling is what
    lets the tag filter compare tags with plain equality.

    Args:
        typed_tags: The tags in the order the person typed them.

    Returns:
        The cleaned tags, in the order of their first appearance.

    Raises:
        ValueError: A cleaned tag is longer than `TAG_MAX_LENGTH`, or there are
            more than `MAXIMUM_TAGS_PER_REFERENCE` distinct tags.
    """
    cleaned_tags: list[str] = []
    for typed_tag in typed_tags:
        tag_without_hash = typed_tag.strip().lstrip("#")
        cleaned_tag = " ".join(tag_without_hash.lower().split())
        if cleaned_tag == "" or cleaned_tag in cleaned_tags:
            continue
        if len(cleaned_tag) > TAG_MAX_LENGTH:
            raise ValueError(f"A tag is at most {TAG_MAX_LENGTH} characters.")
        cleaned_tags.append(cleaned_tag)
    if len(cleaned_tags) > MAXIMUM_TAGS_PER_REFERENCE:
        raise ValueError(
            f"A picture has at most {MAXIMUM_TAGS_PER_REFERENCE} tags."
        )
    return cleaned_tags


def clean_original_file_name(*, uploaded_file_name: str | None) -> str:
    """Turn the file name a browser sent with an upload into the name the board stores.

    A browser sends the name of the picked file, and some send a path with it
    (older Safari sends the whole path, and a folder pick can send
    `Folder/photo.jpg`). Only the last part is the file's own name, and it is
    the part the Moodboard tab compares with newly picked files, so the folders
    are cut off. The name is also trimmed and cut to
    `ORIGINAL_FILE_NAME_MAX_LENGTH` characters so it fits the column.

    Args:
        uploaded_file_name: The name the upload carried, or None when the
            request carried none.

    Returns:
        The file name without any folder path, or an empty string when there
        is no name.
    """
    if uploaded_file_name is None:
        return ""
    last_path_part = uploaded_file_name.replace("\\", "/").split("/")[-1]
    return last_path_part.strip()[:ORIGINAL_FILE_NAME_MAX_LENGTH]


def _clean_tags_in_request(typed_tags: list[str]) -> list[str]:
    """Run `clean_reference_tags` as a Pydantic validator on a request field."""
    return clean_reference_tags(typed_tags=typed_tags)


ReferenceTags = Annotated[list[str], AfterValidator(_clean_tags_in_request)]


class PlanReference(BaseModel):
    """One row from `planner.plan_reference`: one mood board reference of one plan.

    `image_url` is computed here and not stored, so every route that returns a
    reference also tells the browser where its picture is. The URL ends in the
    time the current picture was stored, so the bytes behind one URL never
    change and the browser may cache them for a year. Replacing the picture
    moves that time forward, which gives the picture a new URL.

    Attributes:
        plan_reference_id: The row's id.
        plan_id: The plan whose mood board the reference is on.
        plan_reference_folder_id: The folder the reference is filed in, or None
            while it is unsorted.
        caption: The person's words about the reference, empty when none.
        tags: The reference's tags, already cleaned.
        original_file_name: The name of the file the person picked, without a
            folder path, or an empty string when it is not known. The tab
            compares it with newly picked files to find a second copy.
        source_url: The page the picture was saved from (a Pinterest pin), or
            an empty string for a file the person uploaded.
        image_width_px: Width of the stored picture, so the tab can reserve its
            space before the picture loads.
        image_height_px: Height of the stored picture.
        sort_position: The tile's place inside its folder (or inside the
            unsorted pictures), counted from 1.
        image_stored_at: When the current picture was stored: the time the
            reference was added, or the last time its picture was replaced.
        created_at: When the reference was added.
        updated_at: When the caption or the tags last changed.
        image_url: The address the browser loads the picture from.
    """

    plan_reference_id: UUID
    plan_id: UUID
    plan_reference_folder_id: UUID | None
    caption: str
    tags: list[str]
    original_file_name: str
    source_url: str
    image_width_px: int
    image_height_px: int
    sort_position: int
    image_stored_at: datetime
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def image_url(self) -> str:
        """Build the address the browser's `<img>` tag loads.

        This is the path of
        `GET /api/plans/{plan_id}/references/{plan_reference_id}/image` with the
        time the picture was stored, in milliseconds, as the `v` value, because that route
        tells the browser to cache the image for a year. The `/api` prefix is
        the one `backend/main.py` mounts every router under.
        """
        image_version_ms = int(self.image_stored_at.timestamp() * 1000)
        return (
            f"/api/plans/{self.plan_id}/references/{self.plan_reference_id}"
            f"/image?v={image_version_ms}"
        )


class PlanReferenceFolder(BaseModel):
    """One row from `planner.plan_reference_folder`: one folder of a plan's mood board.

    Attributes:
        plan_reference_folder_id: The row's id.
        plan_id: The plan whose mood board the folder is on.
        folder_name: The label the person sees.
        sort_position: The folder's place on the board, counted from 1.
        created_at: When the folder was added.
        updated_at: When the folder was last renamed.
    """

    plan_reference_folder_id: UUID
    plan_id: UUID
    folder_name: str
    sort_position: int
    created_at: datetime
    updated_at: datetime


class PlanReferenceImage(BaseModel):
    """One row from `planner.plan_reference_image`: the picture of a reference.

    Only `GET /api/plans/{plan_id}/references/{plan_reference_id}/image` reads
    this model, so the image bytes leave the database only when a browser
    shows the tile.

    Attributes:
        plan_reference_id: The reference the picture belongs to.
        image_bytes: The picture as a JPEG file.
        updated_at: When the picture was stored.
    """

    plan_reference_id: UUID
    image_bytes: bytes
    updated_at: datetime


class ReferenceCaptionChange(BaseModel):
    """The body of the request that changes a reference's caption.

    Attributes:
        caption: The new caption. An empty string clears it.
    """

    caption: ReferenceCaption


class ReferenceTagsChange(BaseModel):
    """The body of the request that replaces a reference's tags.

    Attributes:
        tags: The new tags. They are cleaned by `clean_reference_tags` when the
            body is read, so the service only ever sees stored spellings. An
            empty list removes every tag.
    """

    tags: ReferenceTags


class ReferenceFolderNameChange(BaseModel):
    """The body of the requests that create a folder or rename one.

    Attributes:
        folder_name: The folder's name, trimmed and between 1 and
            `FOLDER_NAME_MAX_LENGTH` characters.
    """

    folder_name: FolderName


class ReferenceGroupArrangement(BaseModel):
    """The pictures of one folder, or of the unsorted pictures, in their new order.

    Attributes:
        plan_reference_folder_id: The folder the group is, or None for the
            unsorted pictures.
        plan_reference_ids: The ids of the pictures in the group, in order.
    """

    plan_reference_folder_id: UUID | None
    plan_reference_ids: list[UUID]


class ReferenceArrangement(BaseModel):
    """The body of the request a drag on the Moodboard tab sends.

    It describes the whole board as it should look after the drop: the order of
    the folders, and for each group of pictures which pictures it holds in which
    order. The service refuses it unless it names every folder and every picture
    of the plan exactly once, so a board changed in another tab is not
    overwritten by an old copy.

    Attributes:
        folder_ids: The ids of the plan's folders, in their new order.
        reference_groups: One entry for the unsorted pictures and one for each
            folder.
    """

    folder_ids: list[UUID]
    reference_groups: list[ReferenceGroupArrangement]
