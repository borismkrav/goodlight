"""HTTP routes for the people on a plan.

The plan's People tab lists the people on the plan, adds several from the
person's contact list in one request, changes a role, and removes someone.
Every route has the plan in its path and takes it from `OwnedPlanId`, which checks that the person
in `X-Person-Id` owns the plan. Adding also passes that person to the service
as the owner of the contact, so a contact of another person cannot be put on
the plan. The functions are plain `def` so FastAPI runs the blocking database
calls on a worker thread. `PlanParticipantNotFound` is a 404 and
`PlanParticipantRejected` is a 409, both from `plan_error_handlers.py`.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response

from backend.api.person_dependencies import PersonIdDependency
from backend.api.plan_dependencies import OwnedPlanId
from backend.plan.plan_participant_service import PlanParticipantService
from backend.schemas.participant_models import (
    AddedPlanParticipant,
    AddPlanParticipantsEntry,
    PlanParticipant,
    PlanRoleEntry,
)

plan_participant_router = APIRouter(
    prefix="/plans/{plan_id}/participants", tags=["Plan participants"]
)


def plan_participant_service_from_app(request: Request) -> PlanParticipantService:
    """Return the `PlanParticipantService` built when the process started.

    `main.py` stores that one instance on the app, so a route does not open a
    new Postgres connection.

    Args:
        request: The current HTTP request. Its app holds the service.

    Returns:
        The process-wide plan participant service.
    """
    return request.app.state.plan_participant_service


PlanParticipantServiceDependency = Annotated[
    PlanParticipantService, Depends(dependency=plan_participant_service_from_app)
]


@plan_participant_router.get(path="", response_model=list[PlanParticipant])
def list_plan_participants(
    *,
    plan_id: OwnedPlanId,
    plan_participant_service: PlanParticipantServiceDependency,
) -> list[PlanParticipant]:
    """Return the plan's people in the order they were added."""
    return plan_participant_service.list_plan_participants(plan_id=plan_id)


@plan_participant_router.post(
    path="", response_model=list[AddedPlanParticipant], status_code=201
)
def add_plan_participants(
    *,
    body: AddPlanParticipantsEntry,
    plan_id: OwnedPlanId,
    person_id: PersonIdDependency,
    plan_participant_service: PlanParticipantServiceDependency,
) -> list[AddedPlanParticipant]:
    """Put several of the person's contacts on the plan and return their new ids.

    The contacts are added together or not at all. An empty list, a list with
    the same contact twice, a blank role, or one over 100 characters is a 422.

    Raises:
        PlanParticipantRejected: A contact is archived, is not the person's,
            or is already on the plan, and nobody was added (HTTP 409).
    """
    return plan_participant_service.add_participants(
        plan_id=plan_id,
        owner_person_id=person_id,
        participants=body.participants,
    )


@plan_participant_router.patch(
    path="/{plan_participant_id}/role", response_model=PlanParticipant
)
def change_plan_participant_role(
    *,
    body: PlanRoleEntry,
    plan_participant_id: UUID,
    plan_id: OwnedPlanId,
    plan_participant_service: PlanParticipantServiceDependency,
) -> PlanParticipant:
    """Change the person's role on the plan and return the stored row.

    Raises:
        PlanParticipantNotFound: The plan has no row with this id (HTTP 404).
    """
    return plan_participant_service.change_role(
        plan_id=plan_id,
        plan_participant_id=plan_participant_id,
        plan_role=body.plan_role,
    )


@plan_participant_router.delete(path="/{plan_participant_id}", status_code=204)
def remove_plan_participant(
    *,
    plan_participant_id: UUID,
    plan_id: OwnedPlanId,
    plan_participant_service: PlanParticipantServiceDependency,
) -> Response:
    """Take the person off the plan. Their contact stays in the contact list.

    Raises:
        PlanParticipantNotFound: The plan has no row with this id (HTTP 404).
    """
    plan_participant_service.remove_participant(
        plan_id=plan_id, plan_participant_id=plan_participant_id
    )
    return Response(status_code=204)
