"""HTTP routes for a plan's shoot-day schedule.

The plan's Shoot Day tab reads the blocks, adds and edits a block,
moves or resizes several blocks at once, and unschedules a block here. Every route has the plan in its path and takes it from
`OwnedPlanId`, which checks the person in `X-Person-Id` owns the plan, so one
person cannot read or change another person's day. Session tools write the same
rows through `TimelineService`, so a suggestion from Claude shows up on the tab
as a `suggested` block. The functions are plain `def` so FastAPI runs the
blocking database calls on a worker thread.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from backend.api.plan_dependencies import OwnedPlanId
from backend.plan.timeline_service import TimelineService
from backend.schemas.timeline_models import (
    NewTimelineEntry,
    Timeline,
    TimelineEntry,
    TimelineEntryUpdate,
    TimelineStatusChange,
    TimelineTimeChanges,
)

timeline_router = APIRouter(prefix="/plans/{plan_id}/timeline", tags=["Timeline"])


def timeline_service_from_app(request: Request) -> TimelineService:
    """Return the `TimelineService` built when the process started.

    `main.py` stores that one instance on the app, so a route does not open a
    new Postgres connection.

    Args:
        request: The current HTTP request. Its app holds the service.

    Returns:
        The process-wide timeline service.
    """
    return request.app.state.timeline_service


TimelineServiceDependency = Annotated[
    TimelineService, Depends(dependency=timeline_service_from_app)
]


@timeline_router.get(path="", response_model=Timeline)
def get_timeline(
    *, plan_id: OwnedPlanId, timeline_service: TimelineServiceDependency
) -> Timeline:
    """Return the plan's schedule: the suggested and accepted blocks.

    Removed blocks are left out. They stay stored so Claude does not suggest
    them again.
    """
    return timeline_service.list_timeline(plan_id=plan_id)


@timeline_router.post(path="", response_model=TimelineEntry)
def add_timeline_entry(
    *,
    body: NewTimelineEntry,
    plan_id: OwnedPlanId,
    timeline_service: TimelineServiceDependency,
) -> TimelineEntry:
    """Put a block on the schedule, already accepted, and return it.

    A block that ends at or before its start, or whose ids do not fit its kind,
    is HTTP 422.

    Raises:
        TimelineRejected: The shot or setup is not on the plan, the shot
            or setup is already scheduled, or the block would end after the
            schedule ends (HTTP 409).
    """
    return timeline_service.add_timeline_entry(plan_id=plan_id, new_entry=body)


@timeline_router.put(path="/times", response_model=list[TimelineEntry])
def set_timeline_entry_times(
    *,
    body: TimelineTimeChanges,
    plan_id: OwnedPlanId,
    timeline_service: TimelineServiceDependency,
) -> list[TimelineEntry]:
    """Move or resize several blocks in one call and return the changed blocks.

    A drag, a ripple, and Undo each send their blocks together, so the schedule
    is applied completely or not at all.

    Raises:
        TimelineEntryNotFound: A block id is not a block of the plan (HTTP 404).
        TimelineRejected: A block appears twice in the batch (HTTP 409).
    """
    return timeline_service.set_entry_times(plan_id=plan_id, time_changes=body)


@timeline_router.patch(path="/{timeline_entry_id}", response_model=TimelineEntry)
def update_timeline_entry(
    *,
    body: TimelineEntryUpdate,
    timeline_entry_id: UUID,
    plan_id: OwnedPlanId,
    timeline_service: TimelineServiceDependency,
) -> TimelineEntry:
    """Change the fields sent in the body of one block and return it.

    A field left out keeps its value.

    Raises:
        TimelineEntryNotFound: The plan has no block with this id (HTTP 404).
        TimelineRejected: The block would end before it starts, a field that cannot be empty was cleared, or a shot or
            setup block was renamed (HTTP 409).
    """
    return timeline_service.update_timeline_entry(
        plan_id=plan_id, timeline_entry_id=timeline_entry_id, entry_update=body
    )


@timeline_router.post(path="/{timeline_entry_id}/status", response_model=TimelineEntry)
def set_timeline_entry_status(
    *,
    body: TimelineStatusChange,
    timeline_entry_id: UUID,
    plan_id: OwnedPlanId,
    timeline_service: TimelineServiceDependency,
) -> TimelineEntry:
    """Accept a suggested block, or unschedule a block, and return it.

    Unscheduling never deletes the shot or setup the block stood for.

    Raises:
        TimelineEntryNotFound: The plan has no block with this id (HTTP 404).
        TimelineRejected: The block cannot come back onto the schedule (HTTP 409).
    """
    return timeline_service.set_timeline_entry_status(
        plan_id=plan_id,
        timeline_entry_id=timeline_entry_id,
        timeline_status=body.timeline_status,
    )
