"""Own the gear a plan uses: the kit list on the plan's Kit tab and Claude's gear suggestions.

`PlanGearService` is the one owner of `planner.plan_gear`. A plan's kit list
is separate from the person's inventory (`planner.person_gear`), so a lens
rented for one shoot never becomes a permanent item of theirs. It serves two
callers:

1. The Kit tab lists the kit (`list_plan_gear`), which is also the set of
   items a shot may plan, lists the owned items it can still add
   (`list_owned_gear_choices`), adds an item (`add_plan_gear`), and accepts,
   dismisses, or removes one (`set_plan_gear_status`).
2. The session tools read the person's inventory next to the plan's kit
   (`describe_plan_gear_context`) and store Claude's suggestions
   (`suggest_plan_gear`). A suggestion is a row with status `suggested`, so
   nothing is on the kit list until the person presses Accept.

Every method takes ids the caller has already checked: the plan comes from a
route that checked the person owns it, or from a session tool bound to its session.
"""

from uuid import UUID

from pydantic import BaseModel, Field

from backend.bin.db_service import DbService
from backend.bin.numeric_parameter import to_numeric_parameter
from backend.plan.context_text import (
    NOTHING_YET_PLACEHOLDER,
    join_bullet_lines,
)
from backend.schemas.gear_models import GearInventory
from backend.schemas.plan_gear_models import (
    NewPlanGear,
    OwnedGearChoice,
    PlanGear,
    PlanGearStatus,
    PlanGearSuggestion,
    PlanGearUsage,
)
from backend.schemas.text_comparison import find_item_with_same_name, is_same_name
from backend.user.gear_service import GearService


class PlanGearNotFound(Exception):
    """Raised when a gear row id is not a row of the plan in the URL."""


class PlanGearRejected(Exception):
    """Raised when an item cannot be added to a plan's kit list.

    The route returns this as HTTP 409. Today it means the item is not in the
    person's gear, or it is already on the plan.

    Attributes:
        detail: Why the item was refused, written for the screen.
    """

    def __init__(self, detail: str) -> None:
        """Keep the reason the screen shows.

        Args:
            detail: Why the item was refused.
        """
        self.detail = detail
        super().__init__(detail)


class PlanGearSuggestionOutcome(BaseModel):
    """What `suggest_plan_gear` stored, and what it left out.

    Attributes:
        stored_gear: The rows stored with status `suggested`, in order.
        skipped_reasons: One sentence for each suggestion that was not stored,
            which Claude reads so it does not repeat the mistake.
        fit_warnings: One sentence for each owned lens on the plan that does
            not fit any owned camera body on the plan.
    """

    stored_gear: list[PlanGear] = Field(default_factory=list)
    skipped_reasons: list[str] = Field(default_factory=list)
    fit_warnings: list[str] = Field(default_factory=list)


def _keep_only_unarchived_gear(*, inventory: GearInventory) -> GearInventory:
    """Return the inventory without the cameras, lenses, and adapters the person archived.

    An archived item counts as not owned: it cannot go on a plan as an owned
    item, and Claude is not told about it. Both readers of the inventory in
    this module start from this one filter, so the rule is written once.

    Args:
        inventory: Everything the person owns, archived items included.

    Returns:
        The same inventory with only the items in use.
    """
    unarchived_cameras = [camera for camera in inventory.cameras if not camera.is_archived]
    unarchived_lenses = [lens for lens in inventory.lenses if not lens.is_archived]
    unarchived_mount_adapters = [
        mount_adapter
        for mount_adapter in inventory.mount_adapters
        if not mount_adapter.is_archived
    ]
    return inventory.model_copy(
        update={
            "cameras": unarchived_cameras,
            "lenses": unarchived_lenses,
            "mount_adapters": unarchived_mount_adapters,
        }
    )


def _list_active_owned_items(*, inventory: GearInventory) -> list[OwnedGearChoice]:
    """List every camera, lens, and adapter the person owns and has not archived.

    Args:
        inventory: Everything the person owns, archived items included.

    Returns:
        The items in use, cameras first, then lenses, then adapters.
    """
    unarchived_inventory = _keep_only_unarchived_gear(inventory=inventory)
    owned_items: list[OwnedGearChoice] = []
    for camera in unarchived_inventory.cameras:
        owned_items.append(
            OwnedGearChoice(
                item_id=camera.item_id,
                gear_type="camera",
                display_name=camera.display_name,
            )
        )
    for lens in unarchived_inventory.lenses:
        owned_items.append(
            OwnedGearChoice(
                item_id=lens.item_id,
                gear_type="lens",
                display_name=lens.display_name,
            )
        )
    for mount_adapter in unarchived_inventory.mount_adapters:
        owned_items.append(
            OwnedGearChoice(
                item_id=mount_adapter.item_id,
                gear_type="mount_adapter",
                display_name=mount_adapter.display_name,
            )
        )
    return owned_items


def _find_row_for_same_item(
    *,
    plan_gear_rows: list[PlanGear],
    item_id: UUID | None,
    display_name: str,
    gear_source: str,
) -> PlanGear | None:
    """Find a row that already stands for the same item from the same source.

    A catalog item is the same item when the `item_id` is equal. An item with
    no catalog row is the same item when its name is equal once case and
    spacing are ignored. The source is part of the match, because the same
    lens can be owned on one plan and borrowed on another, and a plan may
    reasonably hold an owned copy and a rented one.

    Args:
        plan_gear_rows: Every row of the plan, removed ones included.
        item_id: The catalog item being added, or None.
        display_name: The name of the item being added.
        gear_source: `owned`, `rented`, or `borrowed`.

    Returns:
        The matching row, or None when the item is new to the plan.
    """
    for plan_gear_row in plan_gear_rows:
        if plan_gear_row.gear_source != gear_source:
            continue
        if item_id is not None:
            if plan_gear_row.item_id == item_id:
                return plan_gear_row
            continue
        row_name_matches = plan_gear_row.item_id is None and is_same_name(
            first_name=plan_gear_row.display_name, second_name=display_name
        )
        if row_name_matches:
            return plan_gear_row
    return None


class PlanGearService:
    """Read and change the kit list of a plan, and store Claude's suggestions for it.

    The class is built once in `main.py` with the database connection and the
    gear service. The gear service is a collaborator because an owned item
    must be checked against the person's inventory, and the tests replace it
    with a fake.
    """

    def __init__(self, *, db_service: DbService, gear_service: GearService) -> None:
        """Keep the services the methods call.

        Args:
            db_service: Runs the `planner.*_plan_gear` stored functions.
            gear_service: Reads the person's inventory.
        """
        self._db_service = db_service
        self._gear_service = gear_service

    def list_plan_gear(self, *, plan_id: UUID) -> list[PlanGear]:
        """Return every row except the removed ones: the Kit tab's rows and the items a shot may plan.

        A removed row stays stored so Claude does not suggest the same item
        again, but the person dropped it, so the screen does not draw it and
        no shot may plan it. A suggested row is kept: the Kit tab shows it
        with Accept and Dismiss, and a shot may plan it while it waits, so
        Claude can suggest a lens and the shots that need it in one reply.

        Args:
            plan_id: The plan whose kit list is read.

        Returns:
            The suggested and accepted rows, oldest first.
        """
        every_plan_gear_row = self._list_every_plan_gear_row(plan_id=plan_id)
        return [
            plan_gear_row
            for plan_gear_row in every_plan_gear_row
            if plan_gear_row.plan_gear_status != "removed"
        ]

    def list_owned_gear_choices(
        self, *, plan_id: UUID, person_id: UUID
    ) -> list[OwnedGearChoice]:
        """Return the owned items the person can still add to the plan.

        The Kit tab's "Add item" form offers these. An item already on the
        plan as owned is left out, so the form cannot offer something the
        service would refuse. A removed row does not hide the item, because
        adding it again restores the row.

        Args:
            plan_id: The plan the item would be added to.
            person_id: The person whose inventory is read.

        Returns:
            The inventory items in use, cameras first, then lenses, then adapters.
        """
        inventory = self._gear_service.get_inventory(person_id=person_id)
        owned_item_ids_on_plan = {
            plan_gear_row.item_id
            for plan_gear_row in self._list_every_plan_gear_row(plan_id=plan_id)
            if plan_gear_row.gear_source == "owned"
            and plan_gear_row.plan_gear_status != "removed"
        }
        return [
            owned_gear_choice
            for owned_gear_choice in _list_active_owned_items(inventory=inventory)
            if owned_gear_choice.item_id not in owned_item_ids_on_plan
        ]

    def add_plan_gear(
        self, *, plan_id: UUID, person_id: UUID, new_plan_gear: NewPlanGear
    ) -> PlanGear:
        """Put an item the person chose on the kit list, already accepted.

        An owned item takes its name and type from the person's inventory,
        not from the request, so a plan can never show a name that disagrees
        with the catalog. An owned item that is not in the inventory, or that
        the person archived, is refused.

        Args:
            plan_id: The plan the item is added to.
            person_id: The person adding it, whose inventory is checked.
            new_plan_gear: The item the person chose.

        Returns:
            The stored row, with status `accepted`.

        Raises:
            PlanGearRejected: The owned item is not in the person's gear, or
                the item is already on the plan.
        """
        item_to_store = new_plan_gear
        if new_plan_gear.gear_source == "owned":
            owned_item = self._find_owned_item_by_id(
                person_id=person_id, item_id=new_plan_gear.item_id
            )
            if owned_item is None:
                raise PlanGearRejected(detail="That item is not in your gear.")
            item_to_store = new_plan_gear.model_copy(
                update={
                    "display_name": owned_item.display_name,
                    "gear_type": owned_item.gear_type,
                }
            )
        every_plan_gear_row = self._list_every_plan_gear_row(plan_id=plan_id)
        row_for_same_item = _find_row_for_same_item(
            plan_gear_rows=every_plan_gear_row,
            item_id=item_to_store.item_id,
            display_name=item_to_store.display_name,
            gear_source=item_to_store.gear_source,
        )
        if row_for_same_item is None:
            return self._insert_plan_gear_row(
                plan_id=plan_id,
                new_plan_gear=item_to_store,
                plan_gear_status="accepted",
            )
        if row_for_same_item.plan_gear_status == "removed":
            return self.set_plan_gear_status(
                plan_id=plan_id,
                plan_gear_id=row_for_same_item.plan_gear_id,
                plan_gear_status="accepted",
            )
        raise PlanGearRejected(detail="That item is already on this plan.")

    def set_plan_gear_status(
        self, *, plan_id: UUID, plan_gear_id: UUID, plan_gear_status: PlanGearStatus
    ) -> PlanGear:
        """Accept a suggestion, dismiss it, or remove an item from the kit list.

        Calls `planner.set_plan_gear_status`, which also checks that the row
        belongs to the plan. A dismissed suggestion and a removed item both get
        the status `removed` and stay stored, so Claude does not suggest them
        again. The trigger `tr_plan_gear_delete_shot_plan_gear_on_remove` then
        takes the item off every shot that planned it, so a shot never lists an
        item the kit no longer has. Accepting a suggestion keeps its shots.

        Args:
            plan_id: The plan the row belongs to. A row of another plan is
                reported as missing.
            plan_gear_id: The row to change.
            plan_gear_status: The status to set.

        Returns:
            The row after the change.

        Raises:
            PlanGearNotFound: The plan has no row with this id.
        """
        changed_row = self._db_service.call_sp_one_or_none(
            sp_name="planner.set_plan_gear_status",
            parameters={
                "_plan_id": plan_id,
                "_plan_gear_id": plan_gear_id,
                "_plan_gear_status": plan_gear_status,
            },
            row_model=PlanGear,
        )
        if changed_row is None:
            raise PlanGearNotFound
        return changed_row

    def count_plan_gear_usage(self, *, plan_id: UUID, plan_gear_id: UUID) -> PlanGearUsage:
        """Count the shots that plan a kit item, so the person is told before it is dismissed or removed.

        Dismissing or removing the item takes it off those shots (see
        `set_plan_gear_status`).
        A row of another plan counts zero, because the stored function only
        counts shots of `plan_id`.

        Args:
            plan_id: The plan the kit row belongs to.
            plan_gear_id: The kit row about to be removed.

        Returns:
            The number of shots, removed ones not counted, that list the item.
        """
        return self._db_service.call_sp_one(
            sp_name="planner.count_plan_gear_usage",
            parameters={"_plan_id": plan_id, "_plan_gear_id": plan_gear_id},
            row_model=PlanGearUsage,
        )

    def suggest_plan_gear(
        self,
        *,
        plan_id: UUID,
        person_id: UUID,
        suggestions: list[PlanGearSuggestion],
    ) -> PlanGearSuggestionOutcome:
        """Store the items Claude suggests as rows with status `suggested`.

        Nothing is on the kit list until the person presses Accept. A
        suggestion is skipped, with a reason Claude reads, when:

        - it is owned but not in the person's gear, because the inventory is
          the only source of owned items;
        - the plan already has the item, so Claude cannot make a second row;
        - the person removed the item, so Claude does not offer it again.

        After storing, owned lenses are checked against the owned bodies on the
        plan, and a lens that fits none of them is reported as a warning.

        Args:
            plan_id: The plan the suggestions are for.
            person_id: The person whose inventory is checked.
            suggestions: The items Claude passed to the tool.

        Returns:
            The stored rows, the reasons for skipped items, and the fit warnings.
        """
        inventory = self._gear_service.get_inventory(person_id=person_id)
        owned_items = _list_active_owned_items(inventory=inventory)
        every_plan_gear_row = self._list_every_plan_gear_row(plan_id=plan_id)
        outcome = PlanGearSuggestionOutcome()
        for suggestion in suggestions:
            suggested_row = self._store_one_suggestion(
                plan_id=plan_id,
                suggestion=suggestion,
                owned_items=owned_items,
                every_plan_gear_row=every_plan_gear_row,
                outcome=outcome,
            )
            if suggested_row is not None:
                every_plan_gear_row.append(suggested_row)
                outcome.stored_gear.append(suggested_row)
        outcome.fit_warnings = self._find_lens_fit_warnings(
            plan_gear_rows=every_plan_gear_row, inventory=inventory
        )
        return outcome

    def describe_plan_gear_context(self, *, plan_id: UUID, person_id: UUID) -> str:
        """Describe the person's inventory and the plan's kit list for Claude to read.

        Claude reads this before it suggests gear, so it suggests items the
        person really owns, by the names the inventory uses, and does not
        repeat an item already on the plan or one the person removed. Ids are
        left out, because Claude never passes an id to a tool.

        Args:
            plan_id: The plan whose kit list is described.
            person_id: The person whose inventory is described.

        Returns:
            Text with two parts: the owned gear in use, and every row on the plan.
        """
        inventory = self._gear_service.get_inventory(person_id=person_id)
        unarchived_inventory = _keep_only_unarchived_gear(inventory=inventory)
        owned_lines: list[str] = []
        for camera in unarchived_inventory.cameras:
            owned_lines.append(
                f"- camera: {camera.display_name} (mount {camera.mount_name}, "
                f"crop factor {camera.crop_factor})"
            )
        for lens in unarchived_inventory.lenses:
            owned_lines.append(
                f"- lens: {lens.display_name} (mount {lens.mount_name}, "
                f"{lens.focal_length_min_mm:g}-{lens.focal_length_max_mm:g}mm, "
                f"f/{lens.max_aperture:g})"
            )
        for mount_adapter in unarchived_inventory.mount_adapters:
            owned_lines.append(f"- mount adapter: {mount_adapter.display_name}")
        owned_text = join_bullet_lines(
            bullet_lines=owned_lines, empty_placeholder=NOTHING_YET_PLACEHOLDER
        )
        plan_gear_lines = [
            f"- {plan_gear_row.display_name} ({plan_gear_row.gear_type}, "
            f"{plan_gear_row.gear_source}, {plan_gear_row.plan_gear_status})"
            for plan_gear_row in self._list_every_plan_gear_row(plan_id=plan_id)
        ]
        plan_text = join_bullet_lines(
            bullet_lines=plan_gear_lines, empty_placeholder=NOTHING_YET_PLACEHOLDER
        )
        return (
            f"Gear the person owns:\n{owned_text}\n\n"
            f"Gear on this plan (a removed item was dropped by the person, so do "
            f"not suggest it again):\n{plan_text}"
        )

    def _store_one_suggestion(
        self,
        *,
        plan_id: UUID,
        suggestion: PlanGearSuggestion,
        owned_items: list[OwnedGearChoice],
        every_plan_gear_row: list[PlanGear],
        outcome: PlanGearSuggestionOutcome,
    ) -> PlanGear | None:
        """Store one suggestion, or record why it was skipped.

        Args:
            plan_id: The plan the suggestion is for.
            suggestion: The item Claude suggested.
            owned_items: The person's inventory in use.
            every_plan_gear_row: Every row of the plan so far, removed ones included.
            outcome: Where the reason is recorded when the suggestion is skipped.

        Returns:
            The stored row, or None when the suggestion was skipped.
        """
        item_to_store = suggestion
        item_id: UUID | None = None
        if suggestion.gear_source == "owned":
            owned_item = find_item_with_same_name(
                items=owned_items,
                name=suggestion.display_name,
                read_name=lambda owned_choice: owned_choice.display_name,
            )
            if owned_item is None:
                outcome.skipped_reasons.append(
                    f"{suggestion.display_name} is not in the person's gear, so it "
                    "cannot be suggested as owned. Suggest it as rented or borrowed, "
                    "or ask the person whether they own it."
                )
                return None
            item_id = owned_item.item_id
            item_to_store = suggestion.model_copy(
                update={
                    "display_name": owned_item.display_name,
                    "gear_type": owned_item.gear_type,
                }
            )
        row_for_same_item = _find_row_for_same_item(
            plan_gear_rows=every_plan_gear_row,
            item_id=item_id,
            display_name=item_to_store.display_name,
            gear_source=item_to_store.gear_source,
        )
        if row_for_same_item is not None:
            if row_for_same_item.plan_gear_status == "removed":
                outcome.skipped_reasons.append(
                    f"{item_to_store.display_name} was removed by the person, so it "
                    "is not suggested again."
                )
            else:
                outcome.skipped_reasons.append(
                    f"{item_to_store.display_name} is already on the plan."
                )
            return None
        new_plan_gear = NewPlanGear(
            item_id=item_id,
            display_name=item_to_store.display_name,
            gear_type=item_to_store.gear_type,
            gear_source=item_to_store.gear_source,
            rental_cost=item_to_store.rental_cost,
            rental_currency=item_to_store.rental_currency,
        )
        return self._insert_plan_gear_row(
            plan_id=plan_id, new_plan_gear=new_plan_gear, plan_gear_status="suggested"
        )

    def _find_lens_fit_warnings(
        self, *, plan_gear_rows: list[PlanGear], inventory: GearInventory
    ) -> list[str]:
        """Name each owned lens on the plan that fits no owned camera body on the plan.

        The check uses the same fits as the Gear screen
        (`GearInventory.camera_lens_fits`), so the kit tab and the Gear screen
        never disagree. It only runs when the plan has an owned body, because
        a lens with no body to compare against is not a mistake yet. Removed
        rows are ignored.

        Args:
            plan_gear_rows: Every row of the plan.
            inventory: The person's inventory with its lens fits.

        Returns:
            One sentence per lens that does not fit, or an empty list.
        """
        rows_in_use = [
            plan_gear_row
            for plan_gear_row in plan_gear_rows
            if plan_gear_row.plan_gear_status != "removed"
            and plan_gear_row.item_id is not None
        ]
        camera_item_ids = {
            plan_gear_row.item_id
            for plan_gear_row in rows_in_use
            if plan_gear_row.gear_type == "camera"
        }
        if not camera_item_ids:
            return []
        fitting_pairs = {
            (camera_lens_fit.camera_item_id, camera_lens_fit.lens_item_id)
            for camera_lens_fit in inventory.camera_lens_fits
        }
        warnings: list[str] = []
        for plan_gear_row in rows_in_use:
            if plan_gear_row.gear_type != "lens":
                continue
            lens_fits_a_plan_camera = any(
                (camera_item_id, plan_gear_row.item_id) in fitting_pairs
                for camera_item_id in camera_item_ids
            )
            if not lens_fits_a_plan_camera:
                warnings.append(
                    f"{plan_gear_row.display_name} does not fit any camera body on "
                    "this plan, even with the adapters the person owns."
                )
        return warnings

    def _find_owned_item_by_id(
        self, *, person_id: UUID, item_id: UUID | None
    ) -> OwnedGearChoice | None:
        """Find an item in the person's inventory in use by its catalog id."""
        inventory = self._gear_service.get_inventory(person_id=person_id)
        for owned_item in _list_active_owned_items(inventory=inventory):
            if owned_item.item_id == item_id:
                return owned_item
        return None

    def _list_every_plan_gear_row(self, *, plan_id: UUID) -> list[PlanGear]:
        """Read every row of the plan, removed ones included, by calling `planner.list_plan_gear`."""
        return self._db_service.call_sp_many(
            sp_name="planner.list_plan_gear",
            parameters={"_plan_id": plan_id},
            row_model=PlanGear,
        )

    def _insert_plan_gear_row(
        self,
        *,
        plan_id: UUID,
        new_plan_gear: NewPlanGear,
        plan_gear_status: PlanGearStatus,
    ) -> PlanGear:
        """Store one row by calling `planner.insert_plan_gear`."""
        return self._db_service.call_sp_one(
            sp_name="planner.insert_plan_gear",
            parameters={
                "_plan_id": plan_id,
                "_item_id": new_plan_gear.item_id,
                "_gear_type": new_plan_gear.gear_type,
                "_display_name": new_plan_gear.display_name,
                "_gear_source": new_plan_gear.gear_source,
                "_rental_cost": to_numeric_parameter(number=new_plan_gear.rental_cost),
                "_rental_currency": new_plan_gear.rental_currency,
                "_plan_gear_status": plan_gear_status,
            },
            row_model=PlanGear,
        )
