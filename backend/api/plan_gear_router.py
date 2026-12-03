"""HTTP routes for the gear a plan uses.

The plan's Kit tab reads the kit list, adds an item, and accepts, dismisses,
or removes one here. Every route has the plan in its path and takes it from
`OwnedPlanId`, which checks the person in `X-Person-Id` owns the plan, so one
person cannot read or change another person's kit. Session tools write the same
rows through `PlanGearService`, so a suggestion from Claude shows up on the
tab as a `suggested` row. The functions are plain `def` so FastAPI runs the
blocking database calls on a worker thread.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from backend.api.person_dependencies import PersonIdDependency
from backend.api.plan_dependencies import OwnedPlanId
from backend.plan.plan_gear_service import PlanGearService
from backend.schemas.plan_gear_models import (
    NewPlanGear,
    OwnedGearChoice,
    PlanGear,
    PlanGearStatusChange,
    PlanGearUsage,
)

plan_gear_router = APIRouter(prefix="/plans/{plan_id}/gear", tags=["Plan gear"])


def plan_gear_service_from_app(request: Request) -> PlanGearService:
    """Return the `PlanGearService` built when the process started.

    `main.py` stores that one instance on the app, so a route does not open a
    new Postgres connection.

    Args:
        request: The current HTTP request. Its app holds the service.

    Returns:
        The process-wide plan gear service.
    """
    return request.app.state.plan_gear_service


PlanGearServiceDependency = Annotated[
    PlanGearService, Depends(dependency=plan_gear_service_from_app)
]


@plan_gear_router.get(path="", response_model=list[PlanGear])
def list_plan_gear(
    *, plan_id: OwnedPlanId, plan_gear_service: PlanGearServiceDependency
) -> list[PlanGear]:
    """Return the plan's kit list: the suggested and accepted items, oldest first.

    Removed items are left out. They stay stored so Claude does not suggest
    them again.
    """
    return plan_gear_service.list_plan_gear(plan_id=plan_id)


@plan_gear_router.get(path="/owned-choices", response_model=list[OwnedGearChoice])
def list_owned_gear_choices(
    *,
    plan_id: OwnedPlanId,
    person_id: PersonIdDependency,
    plan_gear_service: PlanGearServiceDependency,
) -> list[OwnedGearChoice]:
    """Return the items of the person's gear that can still be added to the plan as owned.

    The Kit tab's Add item form lists these. Archived items and items already
    on the plan are left out.
    """
    return plan_gear_service.list_owned_gear_choices(
        plan_id=plan_id, person_id=person_id
    )


@plan_gear_router.post(path="", response_model=PlanGear)
def add_plan_gear(
    *,
    body: NewPlanGear,
    plan_id: OwnedPlanId,
    person_id: PersonIdDependency,
    plan_gear_service: PlanGearServiceDependency,
) -> PlanGear:
    """Put an item on the kit list, already accepted, and return it.

    An owned item names the catalog item in the person's gear (`item_id`).
    A rented or borrowed item is typed in, with an optional price for a rental.

    Raises:
        PlanGearRejected: The owned item is not in the person's gear, or the
            item is already on the plan (HTTP 409).
    """
    return plan_gear_service.add_plan_gear(
        plan_id=plan_id, person_id=person_id, new_plan_gear=body
    )


@plan_gear_router.get(path="/{plan_gear_id}/usage", response_model=PlanGearUsage)
def get_plan_gear_usage(
    *,
    plan_gear_id: UUID,
    plan_id: OwnedPlanId,
    plan_gear_service: PlanGearServiceDependency,
) -> PlanGearUsage:
    """Return how many shots plan the kit item.

    The Kit tab reads this before it dismisses or removes an item, to warn the
    person that the item will also be taken off those shots.
    """
    return plan_gear_service.count_plan_gear_usage(
        plan_id=plan_id, plan_gear_id=plan_gear_id
    )


@plan_gear_router.post(path="/{plan_gear_id}/status", response_model=PlanGear)
def set_plan_gear_status(
    *,
    body: PlanGearStatusChange,
    plan_gear_id: UUID,
    plan_id: OwnedPlanId,
    plan_gear_service: PlanGearServiceDependency,
) -> PlanGear:
    """Accept or dismiss a suggested item, or remove an item from the kit list, and return it.

    Dismissing or removing an item sets its status to `removed`, which also
    takes it off every shot that planned it. Accepting keeps its shots.

    Raises:
        PlanGearNotFound: The plan has no item with this id (HTTP 404).
    """
    return plan_gear_service.set_plan_gear_status(
        plan_id=plan_id,
        plan_gear_id=plan_gear_id,
        plan_gear_status=body.plan_gear_status,
    )
