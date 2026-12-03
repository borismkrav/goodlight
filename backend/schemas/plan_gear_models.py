"""Shared models for the gear a plan uses: the stored rows, the request bodies, and Claude's suggestions.

These are pure Pydantic models with no I/O. `PlanGear` is one row of
`planner.plan_gear`. `NewPlanGear` is what the Kit tab sends when the person
adds an item. `PlanGearSuggestion` is what Claude passes to the
`suggest_plan_gear` tool. The rules that hold for every caller, such as "an
owned item names a catalog item" and "only a rented item has a price", live
on the models, so the route, the tool, and the database check say the same
thing.
"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

# `other` is for an item with no catalog table, such as a tripod or a reflector.
PlanGearType = Literal["camera", "lens", "mount_adapter", "other"]
PlanGearSource = Literal["owned", "rented", "borrowed"]
PlanGearStatus = Literal["suggested", "accepted", "removed"]


class PlanGear(BaseModel):
    """One row from `planner.plan_gear`: one item on one plan's kit list.

    Attributes:
        plan_gear_id: The row's id.
        plan_id: The plan the item is on.
        item_id: The catalog item in `gear.item`, or None for an item that is
            not in the catalog.
        gear_type: `camera`, `lens`, `mount_adapter`, or `other`.
        display_name: The name the plan shows, copied when the row was written
            so an old plan keeps its name when the catalog changes.
        gear_source: `owned`, `rented`, or `borrowed`.
        rental_cost: The price of the rental, set only for a rented item.
        rental_currency: A three-letter currency code, set with `rental_cost`.
        plan_gear_status: `suggested` (Claude proposed it), `accepted` (it is
            on the kit list), or `removed` (the person dropped it).
        created_at: When the row was added.
    """

    plan_gear_id: UUID
    plan_id: UUID
    item_id: UUID | None
    gear_type: PlanGearType
    display_name: str
    gear_source: PlanGearSource
    rental_cost: float | None
    rental_currency: str | None
    plan_gear_status: PlanGearStatus
    created_at: datetime


class PlanGearUsage(BaseModel):
    """How many shots plan one kit item, read before the person dismisses or removes the item.

    Dismissing a suggested kit item or removing an accepted one also takes it
    off every shot that planned it, so the Kit tab asks first and tells the
    person how many shots are affected.

    Attributes:
        shot_count: The shots of the plan, not counting removed ones, that
            list the kit item.
    """

    shot_count: int


class OwnedGearChoice(BaseModel):
    """One item of the person's inventory that can be put on a plan as owned.

    The server builds the name, so the Kit tab and the plan row always use
    the same words for an item, adapters included.

    Attributes:
        item_id: The catalog item.
        gear_type: `camera`, `lens`, or `mount_adapter`.
        display_name: The maker and model, the name the plan row keeps.
    """

    item_id: UUID
    gear_type: PlanGearType
    display_name: str


class _PlanGearDetails(BaseModel):
    """The facts about one item that the Kit tab and Claude both state.

    Attributes:
        display_name: The name the plan shows, such as `Sony FE 24-70mm f/2.8 GM`.
        gear_type: `camera`, `lens`, `mount_adapter`, or `other`.
        gear_source: `owned`, `rented`, or `borrowed`.
        rental_cost: The price of the rental, for a rented item only.
        rental_currency: A three-letter currency code such as `USD`, required
            with `rental_cost`.
    """

    display_name: str = Field(min_length=1, max_length=120)
    gear_type: PlanGearType
    gear_source: PlanGearSource
    rental_cost: float | None = Field(default=None, ge=0)
    rental_currency: str | None = Field(default=None, min_length=3, max_length=3)

    @model_validator(mode="after")
    def check_rental_fields_agree_with_source(self) -> "_PlanGearDetails":
        """Reject a price without a currency, or a price on an item that is not rented.

        The database has the same checks (`ck_plan_gear_rental_cost_has_currency`
        and `ck_plan_gear_rental_only_when_rented`). Checking here as well
        turns a mistake into a 422 the screen can show, and into a tool error
        Claude can read, instead of a database error.
        """
        has_cost = self.rental_cost is not None
        has_currency = self.rental_currency is not None
        if has_cost != has_currency:
            raise ValueError("rental_cost and rental_currency must be given together")
        if has_cost and self.gear_source != "rented":
            raise ValueError("only a rented item has a rental_cost")
        return self


class NewPlanGear(_PlanGearDetails):
    """The body of the request that adds one item to a plan's kit list.

    Attributes:
        item_id: The catalog item, required for an owned item and optional
            for a rented or borrowed one.
    """

    item_id: UUID | None = None

    @model_validator(mode="after")
    def check_owned_item_is_a_catalog_item(self) -> "NewPlanGear":
        """Reject an owned item with no catalog id, because inventory holds only catalog items."""
        if self.gear_source == "owned" and self.item_id is None:
            raise ValueError("an owned item needs the item_id of the item in your gear")
        return self


class PlanGearStatusChange(BaseModel):
    """The body of the request that accepts, removes, or re-suggests an item.

    Attributes:
        plan_gear_status: The status to set.
    """

    plan_gear_status: PlanGearStatus


class PlanGearSuggestion(_PlanGearDetails):
    """One item Claude suggests for the plan, as it passes it to `suggest_plan_gear`.

    Claude never sees item ids. An owned suggestion is matched to the
    person's inventory by `display_name`, and the service finds the id.

    Attributes:
        reason: One short sentence on why the item suits this shoot, which
            Claude says to the person in its reply.
    """

    reason: str = Field(min_length=1, max_length=200)


class PlanGearSuggestions(BaseModel):
    """The arguments of the `suggest_plan_gear` tool.

    Attributes:
        suggestions: The items to suggest, at most ten.
    """

    suggestions: list[PlanGearSuggestion] = Field(min_length=1, max_length=10)
