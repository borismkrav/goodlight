"""HTTP routes for a person's gear.

FastAPI reads the URL and the JSON body, calls `GearService`, and returns the
result. The Gear screen reads the inventory here and changes one item from
its menu: Make Default, Remove Default, Archive, and Unarchive. Each change
returns the whole inventory, so the screen redraws every card from one reply.
Every route needs to know whose gear it touches, so it takes `person_id` from
the `X-Person-Id` header through `PersonIdDependency`. Gear is added in a
general session through the `save_gear` tool and its cards, so the card buttons
live in `session_router.py`, next to the session they belong to. The functions are
plain `def` so FastAPI runs the blocking database calls on a worker thread.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from backend.api.person_dependencies import PersonIdDependency
from backend.schemas.gear_models import GearInventory, OwnedGearUsage
from backend.user.gear_service import GearService

gear_router = APIRouter(prefix="/gear", tags=["Gear"])


def gear_service_from_app(request: Request) -> GearService:
    """Return the `GearService` built when the process started.

    `main.py` stores that one instance on the app, so a route does not open a
    new Postgres connection.

    Args:
        request: The current HTTP request. Its app holds the service.

    Returns:
        The process-wide gear service.
    """
    return request.app.state.gear_service


GearServiceDependency = Annotated[GearService, Depends(dependency=gear_service_from_app)]


class GearDefaultBody(BaseModel):
    """JSON body for Make Default (`true`) and Remove Default (`false`)."""

    is_default: bool


class GearArchivedBody(BaseModel):
    """JSON body for Archive (`true`) and Unarchive (`false`)."""

    is_archived: bool


@gear_router.get(path="/inventory", response_model=GearInventory)
def get_inventory(
    *, person_id: PersonIdDependency, gear_service: GearServiceDependency
) -> GearInventory:
    """Return every camera, lens, and adapter the person owns, and which lens fits which body.

    Archived items are included with `is_archived` set, so the Gear screen can
    show or hide them.
    """
    return gear_service.get_inventory(person_id=person_id)


@gear_router.post(path="/items/{item_id}/default", response_model=GearInventory)
def set_gear_default(
    *,
    body: GearDefaultBody,
    item_id: UUID,
    person_id: PersonIdDependency,
    gear_service: GearServiceDependency,
) -> GearInventory:
    """Make an item the person's default of its gear type, or remove the default.

    Raises:
        GearItemNotOwned: The person does not own the item (HTTP 404).
        GearItemChangeRejected: The item is archived (HTTP 409).
    """
    return gear_service.set_gear_default(
        person_id=person_id, item_id=item_id, is_default=body.is_default
    )


@gear_router.get(path="/items/{item_id}/usage", response_model=OwnedGearUsage)
def get_gear_usage(
    *,
    item_id: UUID,
    person_id: PersonIdDependency,
    gear_service: GearServiceDependency,
) -> OwnedGearUsage:
    """Return how many of the person's plans and shots use the item.

    The Gear screen reads this before it archives an item, to warn the person
    that the item will also be removed from those plan kits and shots.
    """
    return gear_service.count_owned_gear_usage(person_id=person_id, item_id=item_id)


@gear_router.post(path="/items/{item_id}/archive", response_model=GearInventory)
def set_gear_archived(
    *,
    body: GearArchivedBody,
    item_id: UUID,
    person_id: PersonIdDependency,
    gear_service: GearServiceDependency,
) -> GearInventory:
    """Archive an item the person owns, or unarchive it.

    Archiving also removes the item from the person's plan kits and from the
    shots that planned it.

    Raises:
        GearItemNotOwned: The person does not own the item (HTTP 404).
    """
    return gear_service.set_gear_archived(
        person_id=person_id, item_id=item_id, is_archived=body.is_archived
    )
