"""Checks the Notes tab's routes through FastAPI: list, add, open, rename, save, delete.

A fake `PlanNoteService` stands in for the real one and a fake plan service
owns one plan, so the tests run the real routes, request validation, and error
mapping with no database. A wrong rule here would let one person read another person's
notes, or answer 500 for a note that is not on the plan.
"""

from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.person_dependencies import person_id_from_header
from backend.api.plan_dependencies import plan_service_from_app
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.api.plan_note_router import plan_note_router, plan_note_service_from_app
from backend.plan.plan_note_service import (
    NOTE_CHANGED_ELSEWHERE_MESSAGE,
    PlanNoteChangedElsewhere,
    PlanNoteNotFound,
    PlanNoteService,
)
from backend.plan.plan_service import PlanService
from backend.schemas.plan_note_models import (
    PlanNote,
    PlanNoteContentUpdate,
    PlanNoteSummary,
)
from tests.unit.plan_service_fake import OwnedPlanService

PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b1")
PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a1")
KNOWN_NOTE_ID = UUID("00000000-0000-0000-0000-0000000000c1")
SAVED_AT = datetime(year=2026, month=10, day=19, tzinfo=UTC)
EDITOR_STATE: dict[str, Any] = {"root": {"children": [], "type": "root"}}


class FakePlanNoteRouteService:
    """Knows one note, `KNOWN_NOTE_ID`, and records what the routes saved."""

    def __init__(self) -> None:
        """Start with one note and no recorded saves."""
        self.saved_content_updates: list[PlanNoteContentUpdate] = []
        self.deleted_note_ids: list[UUID] = []

    def _known_note(self, *, plan_note_id: UUID) -> PlanNote:
        """Return the known note, or raise as the real service does for any other id."""
        if plan_note_id != KNOWN_NOTE_ID:
            raise PlanNoteNotFound
        return PlanNote(
            plan_note_id=KNOWN_NOTE_ID,
            plan_id=PLAN_ID,
            content_revision=1,
            created_at=SAVED_AT,
            updated_at=SAVED_AT,
        )

    def list_notes(self, *, plan_id: UUID) -> list[PlanNoteSummary]:
        """Return the known note as a rail row."""
        return [
            PlanNoteSummary(
                plan_note_id=KNOWN_NOTE_ID, created_at=SAVED_AT, updated_at=SAVED_AT
            )
        ]

    def get_note(self, *, plan_id: UUID, plan_note_id: UUID) -> PlanNote:
        """Return the known note."""
        return self._known_note(plan_note_id=plan_note_id)

    def create_note(self, *, plan_id: UUID) -> PlanNote:
        """Return the known note as the newly added one."""
        return self._known_note(plan_note_id=KNOWN_NOTE_ID)

    def rename_note(self, *, plan_id: UUID, plan_note_id: UUID, title: str) -> PlanNote:
        """Return the known note with the new title."""
        known_note = self._known_note(plan_note_id=plan_note_id)
        return known_note.model_copy(update={"title": title})

    def save_note_content(
        self,
        *,
        plan_id: UUID,
        plan_note_id: UUID,
        plan_note_content_update: PlanNoteContentUpdate,
    ) -> PlanNote:
        """Record the update and return the known note with that content.

        A base revision other than 1 raises `PlanNoteChangedElsewhere`, as the
        real service does when another tab saved the note first.
        """
        known_note = self._known_note(plan_note_id=plan_note_id)
        if plan_note_content_update.base_content_revision != 1:
            raise PlanNoteChangedElsewhere
        self.saved_content_updates.append(plan_note_content_update)
        return known_note.model_copy(
            update={
                "content_json": plan_note_content_update.content_json,
                "content_text": plan_note_content_update.content_text,
            }
        )

    def delete_note(self, *, plan_id: UUID, plan_note_id: UUID) -> None:
        """Record the delete of the known note."""
        self._known_note(plan_note_id=plan_note_id)
        self.deleted_note_ids.append(plan_note_id)


@pytest.fixture(name="fake_plan_note_service")
def fake_plan_note_service_fixture() -> FakePlanNoteRouteService:
    """Return the fake service the client's routes call."""
    return FakePlanNoteRouteService()


@pytest.fixture(name="client")
def client_fixture(fake_plan_note_service: FakePlanNoteRouteService) -> TestClient:
    """Return a client for an app with only the plan note router and the real error handlers."""
    app = FastAPI()
    register_plan_error_handlers(app)
    app.include_router(router=plan_note_router, prefix="/api")
    app.dependency_overrides[plan_note_service_from_app] = lambda: cast(
        PlanNoteService, fake_plan_note_service
    )
    app.dependency_overrides[plan_service_from_app] = lambda: cast(PlanService, OwnedPlanService(owned_plan_id=PLAN_ID))
    app.dependency_overrides[person_id_from_header] = lambda: PERSON_ID
    return TestClient(app)


def test_listing_returns_the_rail_rows(client: TestClient) -> None:
    """The rail loads one row per note, without the editor state."""
    response = client.get(f"/api/plans/{PLAN_ID}/notes")

    assert response.status_code == 200
    assert response.json()[0]["plan_note_id"] == str(KNOWN_NOTE_ID)
    assert "content_json" not in response.json()[0]


def test_adding_a_note_is_a_201(client: TestClient) -> None:
    """New on the tab creates a note and returns it so the tab can open it."""
    response = client.post(f"/api/plans/{PLAN_ID}/notes")

    assert response.status_code == 201
    assert response.json()["plan_note_id"] == str(KNOWN_NOTE_ID)


def test_opening_a_note_returns_its_content(client: TestClient) -> None:
    """The editor loads the note by its id."""
    response = client.get(f"/api/plans/{PLAN_ID}/notes/{KNOWN_NOTE_ID}")

    assert response.status_code == 200
    assert response.json()["content_json"] is None


def test_saving_content_returns_the_stored_note(
    client: TestClient, fake_plan_note_service: FakePlanNoteRouteService
) -> None:
    """The PUT body is the whole content, and the reply carries the stored note."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/notes/{KNOWN_NOTE_ID}/content",
        json={
            "base_content_revision": 1,
            "content_json": EDITOR_STATE,
            "content_text": "Golden light",
        },
    )

    assert response.status_code == 200
    assert response.json()["content_text"] == "Golden light"
    assert fake_plan_note_service.saved_content_updates[0].content_json == EDITOR_STATE


def test_content_without_a_root_is_a_422(client: TestClient) -> None:
    """A body that is not an editor state is refused before it is stored."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/notes/{KNOWN_NOTE_ID}/content",
        json={"base_content_revision": 1, "content_json": {"children": []}, "content_text": ""},
    )

    assert response.status_code == 422


def test_renaming_returns_the_trimmed_title(client: TestClient) -> None:
    """A title with spaces around it comes back trimmed."""
    response = client.patch(
        f"/api/plans/{PLAN_ID}/notes/{KNOWN_NOTE_ID}/title", json={"title": "  Pier ideas  "}
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Pier ideas"


def test_a_title_over_the_cap_is_a_422(client: TestClient) -> None:
    """The screen gets a reason for a title the database would refuse."""
    response = client.patch(
        f"/api/plans/{PLAN_ID}/notes/{KNOWN_NOTE_ID}/title", json={"title": "x" * 201}
    )

    assert response.status_code == 422


def test_deleting_is_a_204(
    client: TestClient, fake_plan_note_service: FakePlanNoteRouteService
) -> None:
    """A deleted note answers with no body."""
    response = client.delete(f"/api/plans/{PLAN_ID}/notes/{KNOWN_NOTE_ID}")

    assert response.status_code == 204
    assert fake_plan_note_service.deleted_note_ids == [KNOWN_NOTE_ID]


def test_a_note_that_is_not_on_the_plan_is_a_404(client: TestClient) -> None:
    """Opening, renaming, saving, or deleting an unknown note id is reported as missing."""
    unknown_note_url = f"/api/plans/{PLAN_ID}/notes/{uuid4()}"

    assert client.get(unknown_note_url).status_code == 404
    assert client.patch(f"{unknown_note_url}/title", json={"title": "x"}).status_code == 404
    assert (
        client.put(
            f"{unknown_note_url}/content", json={"base_content_revision": 1, "content_json": EDITOR_STATE, "content_text": ""}
        ).status_code
        == 404
    )
    assert client.delete(unknown_note_url).status_code == 404


def test_the_notes_of_a_plan_of_someone_else_are_a_404(client: TestClient) -> None:
    """A plan the caller does not own is reported as missing, for every route."""
    other_plan_url = f"/api/plans/{uuid4()}/notes"

    assert client.get(other_plan_url).status_code == 404
    assert client.post(other_plan_url).status_code == 404
    assert client.get(f"{other_plan_url}/{KNOWN_NOTE_ID}").status_code == 404


def test_a_save_from_an_out_of_date_tab_is_a_409_with_a_plain_reason(
    client: TestClient,
) -> None:
    """The screen keeps the person's words and shows the reason from `detail`."""
    response = client.put(
        f"/api/plans/{PLAN_ID}/notes/{KNOWN_NOTE_ID}/content",
        json={"base_content_revision": 3, "content_json": EDITOR_STATE, "content_text": "x"},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == NOTE_CHANGED_ELSEWHERE_MESSAGE
