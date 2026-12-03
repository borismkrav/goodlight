"""Checks that `PlanNoteService` keeps a plan's notes apart and reports a missing note.

A fake database keeps the note rows in memory, so no Postgres is needed. A
wrong rule here would let one plan open, rename, or delete a note of another
plan, or list notes in an order that moves a note while the person types.
"""

from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from backend.bin.db_service import DbService
from backend.plan.plan_note_service import (
    PlanNoteChangedElsewhere,
    PlanNoteNotFound,
    PlanNoteService,
)
from backend.schemas.plan_note_models import (
    DeletedPlanNote,
    PlanNote,
    PlanNoteContentUpdate,
    PlanNoteSummary,
    PlanNoteTitleUpdate,
)
from tests.unit.stored_function_db_fake import StoredFunctionDbFake

PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a1")
OTHER_PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a2")
FIRST_CREATED_AT = datetime(year=2026, month=10, day=19, hour=12, tzinfo=UTC)
EMPTY_EDITOR_STATE: dict[str, Any] = {"root": {"children": [], "type": "root"}}


class PlanNoteDb(StoredFunctionDbFake):
    """Stand-in for `DbService` that keeps the notes in memory.

    Each method is named after the stored function it fakes.
    """

    def __init__(self) -> None:
        """Start with no notes."""
        self.plan_notes: dict[UUID, PlanNote] = {}
        self.next_created_at = FIRST_CREATED_AT

    def list_plan_notes(self, *, plan_id: UUID) -> list[PlanNoteSummary]:
        """Return the plan's notes as rail rows, newest created first."""
        plan_notes = [note for note in self.plan_notes.values() if note.plan_id == plan_id]
        plan_notes.sort(key=lambda note: note.created_at, reverse=True)
        return [
            PlanNoteSummary(
                plan_note_id=note.plan_note_id,
                title=note.title,
                preview_text=note.content_text[:200],
                created_at=note.created_at,
                updated_at=note.updated_at,
            )
            for note in plan_notes
        ]

    def get_plan_note(self, *, plan_id: UUID, plan_note_id: UUID) -> PlanNote | None:
        """Return the note only when it belongs to the plan."""
        stored_note = self.plan_notes.get(plan_note_id)
        if stored_note is None or stored_note.plan_id != plan_id:
            return None
        return stored_note

    def insert_plan_note(self, *, plan_id: UUID) -> PlanNote:
        """Add an empty note created one minute after the previous one."""
        new_note = PlanNote(
            plan_note_id=uuid4(),
            plan_id=plan_id,
            content_revision=1,
            created_at=self.next_created_at,
            updated_at=self.next_created_at,
        )
        self.next_created_at += timedelta(minutes=1)
        self.plan_notes[new_note.plan_note_id] = new_note
        return new_note

    def update_plan_note_title(
        self, *, plan_id: UUID, plan_note_id: UUID, title: str
    ) -> PlanNote | None:
        """Change the title of a note of the plan, or return None."""
        stored_note = self.get_plan_note(plan_id=plan_id, plan_note_id=plan_note_id)
        if stored_note is None:
            return None
        renamed_note = stored_note.model_copy(update={"title": title})
        self.plan_notes[plan_note_id] = renamed_note
        return renamed_note

    def update_plan_note_content(
        self,
        *,
        plan_id: UUID,
        plan_note_id: UUID,
        base_content_revision: int,
        content_json: dict[str, Any],
        content_text: str,
    ) -> PlanNote | None:
        """Replace the content of a note of the plan, or return None.

        None also comes back when the base revision is not the note's
        revision, as the stored function does when another tab saved first.
        """
        stored_note = self.get_plan_note(plan_id=plan_id, plan_note_id=plan_note_id)
        if stored_note is None or stored_note.content_revision != base_content_revision:
            return None
        saved_note = stored_note.model_copy(
            update={
                "content_json": content_json,
                "content_text": content_text,
                "content_revision": base_content_revision + 1,
            }
        )
        self.plan_notes[plan_note_id] = saved_note
        return saved_note

    def delete_plan_note(
        self, *, plan_id: UUID, plan_note_id: UUID
    ) -> DeletedPlanNote | None:
        """Remove a note of the plan and return its id, or return None."""
        stored_note = self.get_plan_note(plan_id=plan_id, plan_note_id=plan_note_id)
        if stored_note is None:
            return None
        del self.plan_notes[plan_note_id]
        return DeletedPlanNote(plan_note_id=plan_note_id)


@pytest.fixture(name="plan_note_service")
def plan_note_service_fixture() -> PlanNoteService:
    """Return the service over an empty fake database."""
    return PlanNoteService(db_service=cast(DbService, PlanNoteDb()))


def test_a_plan_with_no_notes_lists_nothing(plan_note_service: PlanNoteService) -> None:
    """The rail shows its empty state from an empty list, not an error."""
    assert plan_note_service.list_notes(plan_id=PLAN_ID) == []


def test_a_new_note_is_empty_and_listed(plan_note_service: PlanNoteService) -> None:
    """Pressing New adds a note with no title and no content."""
    created_note = plan_note_service.create_note(plan_id=PLAN_ID)

    assert created_note.title == ""
    assert created_note.content_json is None
    assert created_note.content_text == ""
    listed_notes = plan_note_service.list_notes(plan_id=PLAN_ID)
    assert [note.plan_note_id for note in listed_notes] == [created_note.plan_note_id]


def test_notes_are_listed_newest_first(plan_note_service: PlanNoteService) -> None:
    """A note keeps its place in the rail while the person types in it."""
    older_note = plan_note_service.create_note(plan_id=PLAN_ID)
    newer_note = plan_note_service.create_note(plan_id=PLAN_ID)
    plan_note_service.save_note_content(
        plan_id=PLAN_ID,
        plan_note_id=older_note.plan_note_id,
        plan_note_content_update=PlanNoteContentUpdate(
            base_content_revision=1,
            content_json=EMPTY_EDITOR_STATE, content_text="Edited last"
        ),
    )

    listed_notes = plan_note_service.list_notes(plan_id=PLAN_ID)

    assert [note.plan_note_id for note in listed_notes] == [
        newer_note.plan_note_id,
        older_note.plan_note_id,
    ]


def test_saved_content_is_what_the_next_read_returns(plan_note_service: PlanNoteService) -> None:
    """What the editor saved is what the next visit opens, and the rail previews its text."""
    created_note = plan_note_service.create_note(plan_id=PLAN_ID)
    plan_note_service.save_note_content(
        plan_id=PLAN_ID,
        plan_note_id=created_note.plan_note_id,
        plan_note_content_update=PlanNoteContentUpdate(
            base_content_revision=1,
            content_json=EMPTY_EDITOR_STATE, content_text="Golden light on the pier"
        ),
    )

    opened_note = plan_note_service.get_note(
        plan_id=PLAN_ID, plan_note_id=created_note.plan_note_id
    )

    assert opened_note.content_json == EMPTY_EDITOR_STATE
    assert opened_note.content_text == "Golden light on the pier"
    listed_notes = plan_note_service.list_notes(plan_id=PLAN_ID)
    assert listed_notes[0].preview_text == "Golden light on the pier"


def test_renaming_changes_only_the_title(plan_note_service: PlanNoteService) -> None:
    """A rename leaves the content alone."""
    created_note = plan_note_service.create_note(plan_id=PLAN_ID)
    plan_note_service.save_note_content(
        plan_id=PLAN_ID,
        plan_note_id=created_note.plan_note_id,
        plan_note_content_update=PlanNoteContentUpdate(
            base_content_revision=1,
            content_json=EMPTY_EDITOR_STATE, content_text="Keep me"
        ),
    )

    renamed_note = plan_note_service.rename_note(
        plan_id=PLAN_ID, plan_note_id=created_note.plan_note_id, title="Pier ideas"
    )

    assert renamed_note.title == "Pier ideas"
    assert renamed_note.content_text == "Keep me"


def test_deleting_removes_the_note(plan_note_service: PlanNoteService) -> None:
    """A deleted note is gone from the list and cannot be opened."""
    created_note = plan_note_service.create_note(plan_id=PLAN_ID)

    plan_note_service.delete_note(plan_id=PLAN_ID, plan_note_id=created_note.plan_note_id)

    assert plan_note_service.list_notes(plan_id=PLAN_ID) == []
    with pytest.raises(PlanNoteNotFound):
        plan_note_service.get_note(plan_id=PLAN_ID, plan_note_id=created_note.plan_note_id)


def test_a_note_of_another_plan_is_reported_as_missing(plan_note_service: PlanNoteService) -> None:
    """A note id from one plan opens, renames, saves, and deletes nothing on another plan."""
    created_note = plan_note_service.create_note(plan_id=PLAN_ID)
    note_id = created_note.plan_note_id

    assert plan_note_service.list_notes(plan_id=OTHER_PLAN_ID) == []
    with pytest.raises(PlanNoteNotFound):
        plan_note_service.get_note(plan_id=OTHER_PLAN_ID, plan_note_id=note_id)
    with pytest.raises(PlanNoteNotFound):
        plan_note_service.rename_note(plan_id=OTHER_PLAN_ID, plan_note_id=note_id, title="x")
    with pytest.raises(PlanNoteNotFound):
        plan_note_service.save_note_content(
            plan_id=OTHER_PLAN_ID,
            plan_note_id=note_id,
            plan_note_content_update=PlanNoteContentUpdate(base_content_revision=1, content_json=EMPTY_EDITOR_STATE),
        )
    with pytest.raises(PlanNoteNotFound):
        plan_note_service.delete_note(plan_id=OTHER_PLAN_ID, plan_note_id=note_id)


def test_a_title_is_trimmed() -> None:
    """A title typed with spaces around it is stored without them."""
    assert PlanNoteTitleUpdate(title="  Pier ideas  ").title == "Pier ideas"


def test_a_title_over_the_cap_is_rejected() -> None:
    """The model refuses what the database check would refuse."""
    with pytest.raises(ValidationError):
        PlanNoteTitleUpdate(title="x" * 201)


def test_content_without_a_root_is_rejected() -> None:
    """A body that is not an editor state would save a note the editor cannot open."""
    with pytest.raises(ValidationError):
        PlanNoteContentUpdate(base_content_revision=1, content_json={"children": []})


def test_content_text_over_the_cap_is_rejected() -> None:
    """The plain text has the same cap as the database check."""
    with pytest.raises(ValidationError):
        PlanNoteContentUpdate(base_content_revision=1, content_json=EMPTY_EDITOR_STATE, content_text="x" * 50001)


def test_an_oversized_editor_state_is_rejected() -> None:
    """An editor state over the size cap is a 422, not a database error."""
    oversized_state: dict[str, Any] = {"root": {"text": "x" * 500001}}

    with pytest.raises(ValidationError):
        PlanNoteContentUpdate(base_content_revision=1, content_json=oversized_state)


def test_a_save_from_an_out_of_date_tab_is_refused(
    plan_note_service: PlanNoteService,
) -> None:
    """Two tabs opened revision 1; the second tab's save must not erase the first tab's words."""
    plan_note = plan_note_service.create_note(plan_id=PLAN_ID)
    first_tab_note = plan_note_service.save_note_content(
        plan_id=PLAN_ID,
        plan_note_id=plan_note.plan_note_id,
        plan_note_content_update=PlanNoteContentUpdate(
            base_content_revision=1, content_json=EMPTY_EDITOR_STATE, content_text="A"
        ),
    )

    with pytest.raises(PlanNoteChangedElsewhere):
        plan_note_service.save_note_content(
            plan_id=PLAN_ID,
            plan_note_id=plan_note.plan_note_id,
            plan_note_content_update=PlanNoteContentUpdate(
                base_content_revision=1, content_json=EMPTY_EDITOR_STATE, content_text="B"
            ),
        )

    assert first_tab_note.content_revision == 2
    stored_note = plan_note_service.get_note(
        plan_id=PLAN_ID, plan_note_id=plan_note.plan_note_id
    )
    assert stored_note.content_text == "A"
