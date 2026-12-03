"""FastAPI dependencies shared by every route that acts on one plan.

A route with `{plan_id}` in its path must check that the caller owns that
plan, and a route with `{session_id}` must also check that the session belongs to
the plan. Ten router modules need these checks, and the plan service that
answers them. They live in this module, not in `plan_router.py`, so a router
for shots or notes does not import the plans router to reach them.
"""

from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request

from backend.api.person_dependencies import PersonIdDependency
from backend.plan.plan_service import PlanService


def plan_service_from_app(request: Request) -> PlanService:
    """Return the `PlanService` built when the process started.

    `main.py` stores that one instance on the app before the first request.
    FastAPI calls this for each route that lists it in `Depends`, then
    passes the instance in as `plan_service`. Reading the stored instance
    keeps the route from calling `build_plan_service` and logging into
    Postgres again.

    Args:
        request: The current HTTP request. Its app holds the service.

    Returns:
        The process-wide plan service.
    """
    return request.app.state.plan_service


PlanServiceDependency = Annotated[PlanService, Depends(dependency=plan_service_from_app)]


def owned_plan_id(
    *,
    plan_id: UUID,
    person_id: PersonIdDependency,
    plan_service: PlanServiceDependency,
) -> UUID:
    """Return the `plan_id` in the URL after checking the caller owns it.

    Every route with `{plan_id}` in its path uses this, so one person cannot
    read or change another person's plan.

    Args:
        plan_id: The plan id from the URL.
        person_id: The person from the `X-Person-Id` header.
        plan_service: The process-wide plan service.

    Returns:
        The same `plan_id`.

    Raises:
        PlanNotFound: No plan has this id, or it belongs to someone else.
            `plan_error_handlers.py` turns this into HTTP 404.
    """
    plan_service.assert_plan_owned_by(plan_id=plan_id, person_id=person_id)
    return plan_id


OwnedPlanId = Annotated[UUID, Depends(dependency=owned_plan_id)]


def owned_session_id(
    *,
    plan_id: OwnedPlanId,
    session_id: UUID,
    plan_service: PlanServiceDependency,
) -> UUID:
    """Return the `session_id` in the URL after checking it belongs to the plan.

    Every route with `{session_id}` in its path uses this. `plan_id` is itself
    checked by `owned_plan_id`, so the caller owns the plan and the plan owns
    the session. Without the second check, a caller could put their own plan id
    and another plan's session id in one URL.

    Args:
        plan_id: The plan id from the URL, already checked against the caller.
        session_id: The session id from the URL.
        plan_service: The process-wide plan service.

    Returns:
        The same `session_id`.

    Raises:
        SessionNotFound: The plan has no session with this id.
            `plan_error_handlers.py` turns this into HTTP 404.
    """
    plan_service.assert_session_in_plan(plan_id=plan_id, session_id=session_id)
    return session_id


OwnedSessionId = Annotated[UUID, Depends(dependency=owned_session_id)]
