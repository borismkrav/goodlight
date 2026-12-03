"""Shared models for a plan's notes: the stored rows and the request bodies.

These are pure Pydantic models with no I/O. `PlanNote` is one full row of
`planner.plan_note`, and `PlanNoteSummary` is the shorter row the Notes tab's
rail lists. `PlanNoteTitleUpdate` and `PlanNoteContentUpdate` are the bodies the
tab sends when the person renames a note or the editor autosaves. A note's
content is the editor's own saved state (a Lexical editor state, stored as
JSON) plus the same content as plain text. The rules that hold for every
caller, such as the length caps and "the editor state has a `root`", live on
these models, so the route answers 422 with a reason the screen can show
before the database checks in `R__planner.plan_note.sql` would refuse the same
value.
"""

from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, field_validator

from backend.schemas.editor_state_rules import require_editor_state_within_size

NOTE_TITLE_MAX_CHARACTERS = 200
NOTE_TEXT_MAX_CHARACTERS = 50000
NOTE_CONTENT_JSON_MAX_CHARACTERS = 500000

NoteTitle = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=NOTE_TITLE_MAX_CHARACTERS)
]


class PlanNote(BaseModel):
    """One row from `planner.plan_note`: one note on one plan.

    Attributes:
        plan_note_id: The row's id.
        plan_id: The plan the note belongs to.
        title: The name shown in the rail. An empty string when the person has
            not named the note.
        content_json: The editor's saved state, or None for a note nobody has
            typed in yet.
        content_text: The same content as plain text. An empty string when
            nothing was written.
        content_revision: Goes up by one on every content save. The editor
            sends it back with its next save, so a save from an out-of-date
            tab is refused.
        created_at: When the note was added. It fixes the note's place in the rail.
        updated_at: When the title or the content last changed.
    """

    plan_note_id: UUID
    plan_id: UUID
    title: str = ""
    content_json: dict[str, Any] | None = None
    content_text: str = ""
    content_revision: int
    created_at: datetime
    updated_at: datetime


class DeletedPlanNote(BaseModel):
    """The row `planner.delete_plan_note` returns: the id of the note it deleted.

    The service only needs to know that a row was deleted, so the stored
    function does not return the note's editor state.

    Attributes:
        plan_note_id: The note that was deleted.
    """

    plan_note_id: UUID


class PlanNoteSummary(BaseModel):
    """One note as the Notes tab's rail lists it, without the editor state.

    The rail shows many notes at once, and only the open note needs its full
    content, so a listing leaves `content_json` out.

    Attributes:
        plan_note_id: The note's id.
        title: The name shown in the rail. An empty string when the person has
            not named the note.
        preview_text: The first 200 characters of the note's plain text.
        created_at: When the note was added.
        updated_at: When the title or the content last changed.
    """

    plan_note_id: UUID
    title: str = ""
    preview_text: str = ""
    created_at: datetime
    updated_at: datetime


class PlanNoteTitleUpdate(BaseModel):
    """The body of the request that renames a note.

    Attributes:
        title: The new name, trimmed, at most 200 characters. An empty string
            clears the name.
    """

    title: NoteTitle


class PlanNoteContentUpdate(BaseModel):
    """The body of the request that saves a note's content, always the whole content.

    The editor sends both fields on every autosave, so the stored row always
    equals what the editor shows.

    Attributes:
        base_content_revision: The note's `content_revision` that the editor's
            text started from. The save is refused with 409 when the note has
            a newer revision, because another tab saved it in the meantime.
        content_json: The editor's saved state. It must have a `root` key,
            which is where an editor state starts.
        content_text: The same content as plain text, at most 50,000 characters.
    """

    base_content_revision: int = Field(ge=1)
    content_json: dict[str, Any]
    content_text: str = Field(default="", max_length=NOTE_TEXT_MAX_CHARACTERS)

    @field_validator("content_json")
    @classmethod
    def check_content_json_is_an_editor_state(
        cls, content_json: dict[str, Any]
    ) -> dict[str, Any]:
        """Accept only an object that has a `root` and fits the size cap.

        A body without `root` would be stored and then fail to open in the
        editor, so `require_editor_state_within_size` refuses it with a 422.

        Args:
            content_json: The editor state as sent.

        Returns:
            The same editor state.

        Raises:
            ValueError: The state has no `root`, or its JSON text is longer
                than 500,000 characters.
        """
        return require_editor_state_within_size(
            editor_state=content_json, max_characters=NOTE_CONTENT_JSON_MAX_CHARACTERS
        )
