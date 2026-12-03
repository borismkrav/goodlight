"""HTTP routes for a plan's notes.

The plan's Notes tab lists the notes, adds one, opens one, renames it, saves
its content as the person types, and deletes it. Every route has the plan in
its path and takes it from `OwnedPlanId`, which checks that the person in
`X-Person-Id` owns the plan, so one person cannot read or change another
person's notes. The functions are plain `def` so FastAPI runs the blocking
database calls on a worker thread.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response

from backend.api.plan_dependencies import OwnedPlanId
from backend.plan.plan_note_service import PlanNoteService
from backend.schemas.plan_note_models import (
    PlanNote,
    PlanNoteContentUpdate,
    PlanNoteSummary,
    PlanNoteTitleUpdate,
)

plan_note_router = APIRouter(prefix="/plans/{plan_id}/notes", tags=["Plan notes"])


def plan_note_service_from_app(request: Request) -> PlanNoteService:
    """Return the `PlanNoteService` built when the process started.

    `main.py` stores that one instance on the app, so a route does not open a
    new Postgres connection.

    Args:
        request: The current HTTP request. Its app holds the service.

    Returns:
        The process-wide plan note service.
    """
    return request.app.state.plan_note_service


PlanNoteServiceDependency = Annotated[
    PlanNoteService, Depends(dependency=plan_note_service_from_app)
]


@plan_note_router.get(path="", response_model=list[PlanNoteSummary])
def list_plan_notes(
    *, plan_id: OwnedPlanId, plan_note_service: PlanNoteServiceDependency
) -> list[PlanNoteSummary]:
    """Return the plan's notes as rail rows, newest first, without their content."""
    return plan_note_service.list_notes(plan_id=plan_id)


@plan_note_router.post(path="", response_model=PlanNote, status_code=201)
def create_plan_note(
    *, plan_id: OwnedPlanId, plan_note_service: PlanNoteServiceDependency
) -> PlanNote:
    """Add an empty note to the plan and return it."""
    return plan_note_service.create_note(plan_id=plan_id)


@plan_note_router.get(path="/{plan_note_id}", response_model=PlanNote)
def get_plan_note(
    *,
    plan_note_id: UUID,
    plan_id: OwnedPlanId,
    plan_note_service: PlanNoteServiceDependency,
) -> PlanNote:
    """Return one note with its full content.

    Raises:
        PlanNoteNotFound: The plan has no note with this id (HTTP 404).
    """
    return plan_note_service.get_note(plan_id=plan_id, plan_note_id=plan_note_id)


@plan_note_router.put(path="/{plan_note_id}/content", response_model=PlanNote)
def save_plan_note_content(
    *,
    body: PlanNoteContentUpdate,
    plan_note_id: UUID,
    plan_id: OwnedPlanId,
    plan_note_service: PlanNoteServiceDependency,
) -> PlanNote:
    """Replace the note's whole content and return the stored note.

    An editor state without a `root`, or one that is too large, is a 422.

    Raises:
        PlanNoteNotFound: The plan has no note with this id (HTTP 404).
    """
    return plan_note_service.save_note_content(
        plan_id=plan_id,
        plan_note_id=plan_note_id,
        plan_note_content_update=body,
    )


@plan_note_router.patch(path="/{plan_note_id}/title", response_model=PlanNote)
def rename_plan_note(
    *,
    body: PlanNoteTitleUpdate,
    plan_note_id: UUID,
    plan_id: OwnedPlanId,
    plan_note_service: PlanNoteServiceDependency,
) -> PlanNote:
    """Change the note's title and return the stored note.

    Raises:
        PlanNoteNotFound: The plan has no note with this id (HTTP 404).
    """
    return plan_note_service.rename_note(
        plan_id=plan_id, plan_note_id=plan_note_id, title=body.title
    )


@plan_note_router.delete(path="/{plan_note_id}", status_code=204)
def delete_plan_note(
    *,
    plan_note_id: UUID,
    plan_id: OwnedPlanId,
    plan_note_service: PlanNoteServiceDependency,
) -> Response:
    """Delete the note.

    Raises:
        PlanNoteNotFound: The plan has no note with this id (HTTP 404).
    """
    plan_note_service.delete_note(plan_id=plan_id, plan_note_id=plan_note_id)
    return Response(status_code=204)
