"""Own a plan's notes: list them, add one, rename it, save its content, and delete it.

`PlanNoteService` is the one owner of `planner.plan_note`. A plan has any
number of notes, and they can be written at any time. The Notes tab lists them
in a rail (`list_notes`), adds an empty one (`create_note`), opens one
(`get_note`), renames it (`rename_note`), saves the editor's content as the
person types (`save_note_content`), and deletes it (`delete_note`).

There is no rule about when a note may be written. The shoot date does not
matter, so a person can keep ideas on a plan long before the shoot.

Every method takes ids the caller has already checked: the route checked that
the person owns the plan. The note id is matched together with the plan id in
every stored function, so a note of another plan is reported as missing.
"""

from uuid import UUID

from psycopg.types.json import Jsonb

from backend.bin.db_service import DbService
from backend.schemas.plan_note_models import (
    DeletedPlanNote,
    PlanNote,
    PlanNoteContentUpdate,
    PlanNoteSummary,
)


class PlanNoteNotFound(Exception):
    """Raised when a note id is not a note of the plan in the URL."""


# The sentence the 409 carries when another tab saved the note first. The
# screen keeps the person's words and offers to load the newer note or keep
# theirs.
NOTE_CHANGED_ELSEWHERE_MESSAGE = (
    "This note was changed in another tab or window since you opened it."
)


class PlanNoteChangedElsewhere(Exception):
    """Raised when a content save started from an older revision of the note.

    Another browser tab or window saved the note after this editor loaded it,
    so storing this save would silently erase that newer text. The route
    answers 409.

    Attributes:
        detail: The sentence the 409 carries.
    """

    def __init__(self) -> None:
        """Keep the sentence the route returns as HTTP 409."""
        self.detail = NOTE_CHANGED_ELSEWHERE_MESSAGE
        super().__init__(self.detail)


class PlanNoteService:
    """Read and change the notes of a plan.

    The class is built once in `main.py` with the database connection, and
    the tests replace the connection with a fake.
    """

    def __init__(self, *, db_service: DbService) -> None:
        """Keep the connection the methods call through.

        Args:
            db_service: Runs the `planner.*_plan_note*` stored functions.
        """
        self._db_service = db_service

    def list_notes(self, *, plan_id: UUID) -> list[PlanNoteSummary]:
        """Return the plan's notes as rail rows, newest first.

        The rows carry a preview and no editor state, so a plan with many
        notes does not send every note's content to draw the rail.

        Args:
            plan_id: The plan whose notes are listed.

        Returns:
            One summary per note, newest first. Empty when the plan has none.
        """
        return self._db_service.call_sp_many(
            sp_name="planner.list_plan_notes",
            parameters={"_plan_id": plan_id},
            row_model=PlanNoteSummary,
        )

    def get_note(self, *, plan_id: UUID, plan_note_id: UUID) -> PlanNote:
        """Return one note with its full content.

        Args:
            plan_id: The plan the note belongs to.
            plan_note_id: The note to read.

        Returns:
            The stored note.

        Raises:
            PlanNoteNotFound: The plan has no note with this id.
        """
        stored_note = self._db_service.call_sp_one_or_none(
            sp_name="planner.get_plan_note",
            parameters={"_plan_id": plan_id, "_plan_note_id": plan_note_id},
            row_model=PlanNote,
        )
        if stored_note is None:
            raise PlanNoteNotFound
        return stored_note

    def create_note(self, *, plan_id: UUID) -> PlanNote:
        """Add an empty note to the plan.

        The note starts with no title and no content. The person names it and
        types in it afterwards, so creating one never waits on the editor.

        Args:
            plan_id: The plan the note is added to.

        Returns:
            The new note.
        """
        return self._db_service.call_sp_one(
            sp_name="planner.insert_plan_note",
            parameters={"_plan_id": plan_id},
            row_model=PlanNote,
        )

    def rename_note(self, *, plan_id: UUID, plan_note_id: UUID, title: str) -> PlanNote:
        """Change the title of one note.

        Args:
            plan_id: The plan the note belongs to.
            plan_note_id: The note to rename.
            title: The new title, empty to clear it.

        Returns:
            The note after the change.

        Raises:
            PlanNoteNotFound: The plan has no note with this id.
        """
        renamed_note = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_plan_note_title",
            parameters={
                "_plan_id": plan_id,
                "_plan_note_id": plan_note_id,
                "_title": title,
            },
            row_model=PlanNote,
        )
        if renamed_note is None:
            raise PlanNoteNotFound
        return renamed_note

    def save_note_content(
        self,
        *,
        plan_id: UUID,
        plan_note_id: UUID,
        plan_note_content_update: PlanNoteContentUpdate,
    ) -> PlanNote:
        """Replace the whole content of one note, unless another tab saved it first.

        The whole content is replaced each time, because the editor sends the
        full state and its plain text on every autosave. The editor also sends
        `base_content_revision`, the revision its text started from, and the
        stored function writes only while the note still has it. When nothing
        is written, the note is read once to tell a missing note from one that
        another browser tab changed, because the two need different answers:
        the first is gone, the second must not be silently overwritten.

        Args:
            plan_id: The plan the note belongs to.
            plan_note_id: The note to save into.
            plan_note_content_update: The editor state, its plain text, and the
                revision the editor started from.

        Returns:
            The note after the save, with its new revision and save time.

        Raises:
            PlanNoteNotFound: The plan has no note with this id.
            PlanNoteChangedElsewhere: The note has a newer revision than the
                one the editor started from.
        """
        saved_note = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_plan_note_content",
            parameters={
                "_plan_id": plan_id,
                "_plan_note_id": plan_note_id,
                "_base_content_revision": plan_note_content_update.base_content_revision,
                "_content_json": Jsonb(obj=plan_note_content_update.content_json),
                "_content_text": plan_note_content_update.content_text,
            },
            row_model=PlanNote,
        )
        if saved_note is not None:
            return saved_note
        self.get_note(plan_id=plan_id, plan_note_id=plan_note_id)
        raise PlanNoteChangedElsewhere

    def delete_note(self, *, plan_id: UUID, plan_note_id: UUID) -> None:
        """Remove one note from the plan.

        Args:
            plan_id: The plan the note belongs to.
            plan_note_id: The note to delete.

        Raises:
            PlanNoteNotFound: The plan has no note with this id.
        """
        deleted_note = self._db_service.call_sp_one_or_none(
            sp_name="planner.delete_plan_note",
            parameters={"_plan_id": plan_id, "_plan_note_id": plan_note_id},
            row_model=DeletedPlanNote,
        )
        if deleted_note is None:
            raise PlanNoteNotFound
