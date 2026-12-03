"""Checks that `PlanGearService` keeps a plan's kit list apart from the person's inventory and honors the person's choices.

A fake database keeps the kit rows in memory and a fake gear service returns a
fixed inventory, so no Postgres is needed. A wrong rule here would put gear
the person does not own on a plan as owned, suggest an item the person already
removed, or let a rented lens become a permanent item of theirs.
"""

from datetime import UTC, datetime
from decimal import Decimal
from typing import cast
from uuid import UUID, uuid4

import pytest

from backend.bin.db_service import DbService
from backend.plan.plan_gear_service import (
    PlanGearNotFound,
    PlanGearRejected,
    PlanGearService,
)
from backend.schemas.gear_models import (
    CameraLensFit,
    GearInventory,
    OwnedCamera,
    OwnedLens,
)
from backend.schemas.plan_gear_models import (
    NewPlanGear,
    PlanGear,
    PlanGearSuggestion,
    PlanGearUsage,
)
from backend.user.gear_service import GearService
from tests.unit.stored_function_db_fake import StoredFunctionDbFake

PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b1")
PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a1")
OTHER_PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a2")
MOUNT_ID = UUID("00000000-0000-0000-0000-0000000000d1")
CAMERA_ITEM_ID = UUID("00000000-0000-0000-0000-0000000000e1")
FITTING_LENS_ITEM_ID = UUID("00000000-0000-0000-0000-0000000000e2")
MISFIT_LENS_ITEM_ID = UUID("00000000-0000-0000-0000-0000000000e3")
ARCHIVED_LENS_ITEM_ID = UUID("00000000-0000-0000-0000-0000000000e4")
NOW = datetime(year=2026, month=10, day=19, hour=12, tzinfo=UTC)


def _owned_camera() -> OwnedCamera:
    """Return the one camera body the person owns."""
    return OwnedCamera(
        item_id=CAMERA_ITEM_ID,
        maker="Sony",
        model="A7 IV",
        mount_id=MOUNT_ID,
        mount_name="Sony E",
        crop_factor=1,
        record_status="accepted",
        record_source="lensfun",
        quantity=1,
        is_default=True,
        is_archived=False,
    )


def _owned_lens(*, item_id: UUID, model: str, is_archived: bool = False) -> OwnedLens:
    """Return a lens the person owns."""
    return OwnedLens(
        item_id=item_id,
        maker="Sony",
        model=model,
        mount_id=MOUNT_ID,
        mount_name="Sony E",
        focal_length_min_mm=24,
        focal_length_max_mm=70,
        max_aperture=2.8,
        record_status="accepted",
        record_source="lensfun",
        quantity=1,
        is_default=False,
        is_archived=is_archived,
    )


class FixedInventoryGearService:
    """Stand-in for `GearService` that returns one fixed inventory."""

    def get_inventory(self, *, person_id: UUID) -> GearInventory:
        """Return a body, a lens that fits it, a lens that does not, and an archived lens."""
        return GearInventory(
            cameras=[_owned_camera()],
            lenses=[
                _owned_lens(item_id=FITTING_LENS_ITEM_ID, model="FE 24-70mm f/2.8 GM"),
                _owned_lens(item_id=MISFIT_LENS_ITEM_ID, model="Old Adapted 28mm"),
                _owned_lens(
                    item_id=ARCHIVED_LENS_ITEM_ID,
                    model="Sold 85mm",
                    is_archived=True,
                ),
            ],
            camera_lens_fits=[
                CameraLensFit(
                    camera_item_id=CAMERA_ITEM_ID, lens_item_id=FITTING_LENS_ITEM_ID
                )
            ],
        )


class PlanGearDb(StoredFunctionDbFake):
    """Stand-in for `DbService` that keeps kit rows in memory.

    Each method is named after the stored function it fakes.
    """

    def __init__(self) -> None:
        """Start with no rows."""
        self.plan_gear_rows: list[PlanGear] = []
        self.sent_rental_costs: list[object] = []
        self.shot_counts_by_plan_gear_id: dict[UUID, int] = {}

    def list_plan_gear(self, *, plan_id: UUID) -> list[PlanGear]:
        """Return the rows of the plan, oldest first."""
        return [row for row in self.plan_gear_rows if row.plan_id == plan_id]

    def insert_plan_gear(self, **row_fields: object) -> PlanGear:
        """Store one row from the stored function's arguments and return it."""
        self.sent_rental_costs.append(row_fields["rental_cost"])
        plan_gear_row = PlanGear(
            plan_gear_id=uuid4(),
            plan_id=cast(UUID, row_fields["plan_id"]),
            item_id=cast(UUID | None, row_fields["item_id"]),
            gear_type=row_fields["gear_type"],  # type: ignore[arg-type]
            display_name=cast(str, row_fields["display_name"]),
            gear_source=row_fields["gear_source"],  # type: ignore[arg-type]
            rental_cost=cast(float | None, row_fields["rental_cost"]),
            rental_currency=cast(str | None, row_fields["rental_currency"]),
            plan_gear_status=row_fields["plan_gear_status"],  # type: ignore[arg-type]
            created_at=NOW,
        )
        self.plan_gear_rows.append(plan_gear_row)
        return plan_gear_row

    def set_plan_gear_status(
        self, *, plan_id: UUID, plan_gear_id: UUID, plan_gear_status: str
    ) -> PlanGear | None:
        """Change the status of one row of the plan, or return None when there is none."""
        for index, plan_gear_row in enumerate(self.plan_gear_rows):
            if plan_gear_row.plan_id == plan_id and plan_gear_row.plan_gear_id == plan_gear_id:
                changed_row = plan_gear_row.model_copy(
                    update={"plan_gear_status": plan_gear_status}
                )
                self.plan_gear_rows[index] = changed_row
                return changed_row
        return None


    def count_plan_gear_usage(self, *, plan_id: UUID, plan_gear_id: UUID) -> PlanGearUsage:
        """Return the shot count a test set for the row, or zero, like the stored function."""
        return PlanGearUsage(
            shot_count=self.shot_counts_by_plan_gear_id.get(plan_gear_id, 0)
        )


@pytest.fixture(name="plan_gear_db")
def plan_gear_db_fixture() -> PlanGearDb:
    """Return an empty fake database."""
    return PlanGearDb()


@pytest.fixture(name="plan_gear_service")
def plan_gear_service_fixture(plan_gear_db: PlanGearDb) -> PlanGearService:
    """Return the service over the fake database and the fixed inventory."""
    return PlanGearService(
        db_service=cast(DbService, plan_gear_db),
        gear_service=cast(GearService, FixedInventoryGearService()),
    )


def _rented_tripod() -> NewPlanGear:
    """Return a rented tripod that is not in the catalog, with a price."""
    return NewPlanGear(
        display_name="Carbon tripod",
        gear_type="other",
        gear_source="rented",
        rental_cost=12.5,
        rental_currency="USD",
    )


def _suggest(*, display_name: str, gear_source: str = "owned") -> PlanGearSuggestion:
    """Return a suggestion of an item by name."""
    return PlanGearSuggestion(
        display_name=display_name,
        gear_type="lens",
        gear_source=gear_source,  # type: ignore[arg-type]
        reason="Wide enough for the skyline.",
    )


def test_an_owned_item_takes_its_name_and_type_from_the_inventory(
    plan_gear_service: PlanGearService,
) -> None:
    """The request cannot make a plan show a name that disagrees with the catalog."""
    stored_row = plan_gear_service.add_plan_gear(
        plan_id=PLAN_ID,
        person_id=PERSON_ID,
        new_plan_gear=NewPlanGear(
            item_id=FITTING_LENS_ITEM_ID,
            display_name="whatever the client typed",
            gear_type="other",
            gear_source="owned",
        ),
    )

    assert stored_row.display_name == "Sony FE 24-70mm f/2.8 GM"
    assert stored_row.gear_type == "lens"
    assert stored_row.plan_gear_status == "accepted"


def test_an_owned_item_outside_the_inventory_is_refused(
    plan_gear_service: PlanGearService,
) -> None:
    """An archived lens counts as not owned, so it cannot go on a plan as owned."""
    with pytest.raises(PlanGearRejected):
        plan_gear_service.add_plan_gear(
            plan_id=PLAN_ID,
            person_id=PERSON_ID,
            new_plan_gear=NewPlanGear(
                item_id=ARCHIVED_LENS_ITEM_ID,
                display_name="Sold 85mm",
                gear_type="lens",
                gear_source="owned",
            ),
        )


def test_the_rental_price_reaches_the_stored_function_as_a_decimal(
    plan_gear_service: PlanGearService, plan_gear_db: PlanGearDb
) -> None:
    """A float is sent as double precision and the stored function declares numeric, so it is a Decimal."""
    plan_gear_service.add_plan_gear(
        plan_id=PLAN_ID, person_id=PERSON_ID, new_plan_gear=_rented_tripod()
    )

    assert plan_gear_db.sent_rental_costs == [Decimal("12.5")]
    assert isinstance(plan_gear_db.sent_rental_costs[0], Decimal)


def test_a_rented_item_is_stored_with_its_price_and_never_touches_the_inventory(
    plan_gear_service: PlanGearService, plan_gear_db: PlanGearDb
) -> None:
    """A rental is a row of the plan only, with the price the person typed."""
    stored_row = plan_gear_service.add_plan_gear(
        plan_id=PLAN_ID, person_id=PERSON_ID, new_plan_gear=_rented_tripod()
    )

    assert stored_row.item_id is None
    assert stored_row.rental_cost == 12.5
    assert stored_row.rental_currency == "USD"
    assert plan_gear_db.plan_gear_rows == [stored_row]


def test_adding_the_same_item_twice_is_refused_but_a_removed_item_comes_back(
    plan_gear_service: PlanGearService,
) -> None:
    """A second Add does not make a second row, and Add after Remove restores the first."""
    first_row = plan_gear_service.add_plan_gear(
        plan_id=PLAN_ID, person_id=PERSON_ID, new_plan_gear=_rented_tripod()
    )
    with pytest.raises(PlanGearRejected):
        plan_gear_service.add_plan_gear(
            plan_id=PLAN_ID, person_id=PERSON_ID, new_plan_gear=_rented_tripod()
        )

    plan_gear_service.set_plan_gear_status(
        plan_id=PLAN_ID, plan_gear_id=first_row.plan_gear_id, plan_gear_status="removed"
    )
    restored_row = plan_gear_service.add_plan_gear(
        plan_id=PLAN_ID, person_id=PERSON_ID, new_plan_gear=_rented_tripod()
    )

    assert restored_row.plan_gear_id == first_row.plan_gear_id
    assert restored_row.plan_gear_status == "accepted"


def test_the_usage_of_a_kit_item_is_the_number_of_shots_that_plan_it(
    plan_gear_service: PlanGearService, plan_gear_db: PlanGearDb
) -> None:
    """The Kit tab shows this number in the confirm dialog before an item is removed."""
    stored_row = plan_gear_service.add_plan_gear(
        plan_id=PLAN_ID, person_id=PERSON_ID, new_plan_gear=_rented_tripod()
    )
    plan_gear_db.shot_counts_by_plan_gear_id[stored_row.plan_gear_id] = 3

    plan_gear_usage = plan_gear_service.count_plan_gear_usage(
        plan_id=PLAN_ID, plan_gear_id=stored_row.plan_gear_id
    )

    assert plan_gear_usage == PlanGearUsage(shot_count=3)


def test_the_kit_tab_list_leaves_removed_items_out(
    plan_gear_service: PlanGearService,
) -> None:
    """A removed row stays stored for Claude, but the screen does not draw it."""
    stored_row = plan_gear_service.add_plan_gear(
        plan_id=PLAN_ID, person_id=PERSON_ID, new_plan_gear=_rented_tripod()
    )
    plan_gear_service.set_plan_gear_status(
        plan_id=PLAN_ID, plan_gear_id=stored_row.plan_gear_id, plan_gear_status="removed"
    )

    assert plan_gear_service.list_plan_gear(plan_id=PLAN_ID) == []


def test_the_list_keeps_suggested_and_accepted_items_and_leaves_removed_ones_out(
    plan_gear_service: PlanGearService,
) -> None:
    """A shot may plan an accepted item or one still waiting for the person, never one the person removed."""
    accepted_row = plan_gear_service.add_plan_gear(
        plan_id=PLAN_ID, person_id=PERSON_ID, new_plan_gear=_rented_tripod()
    )
    suggestion_outcome = plan_gear_service.suggest_plan_gear(
        plan_id=PLAN_ID,
        person_id=PERSON_ID,
        suggestions=[_suggest(display_name="Sony FE 24-70mm f/2.8 GM")],
    )
    removed_row = plan_gear_service.add_plan_gear(
        plan_id=PLAN_ID,
        person_id=PERSON_ID,
        new_plan_gear=NewPlanGear(
            display_name="Light stand", gear_type="other", gear_source="borrowed"
        ),
    )
    plan_gear_service.set_plan_gear_status(
        plan_id=PLAN_ID, plan_gear_id=removed_row.plan_gear_id, plan_gear_status="removed"
    )

    listed_rows = plan_gear_service.list_plan_gear(plan_id=PLAN_ID)

    suggested_row = suggestion_outcome.stored_gear[0]
    assert [row.plan_gear_id for row in listed_rows] == [
        accepted_row.plan_gear_id,
        suggested_row.plan_gear_id,
    ]


def test_a_row_of_another_plan_is_reported_as_missing(
    plan_gear_service: PlanGearService,
) -> None:
    """A row id from plan A in plan B's URL changes nothing."""
    stored_row = plan_gear_service.add_plan_gear(
        plan_id=PLAN_ID, person_id=PERSON_ID, new_plan_gear=_rented_tripod()
    )

    with pytest.raises(PlanGearNotFound):
        plan_gear_service.set_plan_gear_status(
            plan_id=OTHER_PLAN_ID,
            plan_gear_id=stored_row.plan_gear_id,
            plan_gear_status="accepted",
        )


def test_an_owned_suggestion_is_matched_to_the_inventory_by_name(
    plan_gear_service: PlanGearService,
) -> None:
    """Claude passes a name, and the service finds the catalog item, ignoring case and spacing."""
    suggestion_outcome = plan_gear_service.suggest_plan_gear(
        plan_id=PLAN_ID,
        person_id=PERSON_ID,
        suggestions=[_suggest(display_name="sony fe 24-70mm F/2.8 gm")],
    )

    assert [row.item_id for row in suggestion_outcome.stored_gear] == [FITTING_LENS_ITEM_ID]
    assert suggestion_outcome.stored_gear[0].plan_gear_status == "suggested"
    assert suggestion_outcome.skipped_reasons == []


def test_an_owned_suggestion_of_gear_the_person_does_not_own_is_skipped_with_a_reason(
    plan_gear_service: PlanGearService, plan_gear_db: PlanGearDb
) -> None:
    """Claude is told to suggest it as rented, instead of the plan claiming the person owns it."""
    suggestion_outcome = plan_gear_service.suggest_plan_gear(
        plan_id=PLAN_ID,
        person_id=PERSON_ID,
        suggestions=[_suggest(display_name="Sigma 14mm f/1.8 Art")],
    )

    assert suggestion_outcome.stored_gear == []
    assert "not in the person's gear" in suggestion_outcome.skipped_reasons[0]
    assert plan_gear_db.plan_gear_rows == []


def test_an_item_the_person_removed_is_not_suggested_again(
    plan_gear_service: PlanGearService,
) -> None:
    """Dismissing a suggestion means Claude does not offer it on the next message."""
    first_outcome = plan_gear_service.suggest_plan_gear(
        plan_id=PLAN_ID,
        person_id=PERSON_ID,
        suggestions=[_suggest(display_name="Sony FE 24-70mm f/2.8 GM")],
    )
    plan_gear_service.set_plan_gear_status(
        plan_id=PLAN_ID,
        plan_gear_id=first_outcome.stored_gear[0].plan_gear_id,
        plan_gear_status="removed",
    )

    second_outcome = plan_gear_service.suggest_plan_gear(
        plan_id=PLAN_ID,
        person_id=PERSON_ID,
        suggestions=[_suggest(display_name="Sony FE 24-70mm f/2.8 GM")],
    )

    assert second_outcome.stored_gear == []
    assert "removed by the person" in second_outcome.skipped_reasons[0]


def test_a_free_text_suggestion_is_stored_as_rented_with_no_catalog_item(
    plan_gear_service: PlanGearService,
) -> None:
    """A rented tripod has no catalog row, so it is stored by name and type only."""
    suggestion_outcome = plan_gear_service.suggest_plan_gear(
        plan_id=PLAN_ID,
        person_id=PERSON_ID,
        suggestions=[
            PlanGearSuggestion(
                display_name="Carbon tripod",
                gear_type="other",
                gear_source="rented",
                reason="Long exposure at blue hour.",
            )
        ],
    )

    stored_row = suggestion_outcome.stored_gear[0]
    assert stored_row.item_id is None
    assert stored_row.gear_type == "other"


def test_a_lens_that_fits_no_body_on_the_plan_is_reported_as_a_warning(
    plan_gear_service: PlanGearService,
) -> None:
    """The kit uses the Gear screen's fits, so a lens that cannot mount is called out."""
    plan_gear_service.add_plan_gear(
        plan_id=PLAN_ID,
        person_id=PERSON_ID,
        new_plan_gear=NewPlanGear(
            item_id=CAMERA_ITEM_ID,
            display_name="Sony A7 IV",
            gear_type="camera",
            gear_source="owned",
        ),
    )

    suggestion_outcome = plan_gear_service.suggest_plan_gear(
        plan_id=PLAN_ID,
        person_id=PERSON_ID,
        suggestions=[
            _suggest(display_name="Sony FE 24-70mm f/2.8 GM"),
            _suggest(display_name="Sony Old Adapted 28mm"),
        ],
    )

    assert len(suggestion_outcome.fit_warnings) == 1
    assert "Old Adapted 28mm" in suggestion_outcome.fit_warnings[0]


def test_the_context_text_lists_the_inventory_by_name_and_the_plan_rows_with_status(
    plan_gear_service: PlanGearService,
) -> None:
    """Claude reads names and statuses, never ids, and never the archived lens."""
    plan_gear_service.add_plan_gear(
        plan_id=PLAN_ID, person_id=PERSON_ID, new_plan_gear=_rented_tripod()
    )

    context_text = plan_gear_service.describe_plan_gear_context(
        plan_id=PLAN_ID, person_id=PERSON_ID
    )

    assert "Sony A7 IV" in context_text
    assert "Sony FE 24-70mm f/2.8 GM" in context_text
    assert "Sold 85mm" not in context_text
    assert "Carbon tripod (other, rented, accepted)" in context_text
    assert str(CAMERA_ITEM_ID) not in context_text


def test_a_price_without_a_currency_is_rejected_by_the_model() -> None:
    """The route answers 422 for it, and the tool answers Claude with an error."""
    with pytest.raises(ValueError, match="given together"):
        NewPlanGear(
            display_name="Tripod",
            gear_type="other",
            gear_source="rented",
            rental_cost=5,
        )


def test_a_price_on_a_borrowed_item_is_rejected_by_the_model() -> None:
    """Only a rented item has a price."""
    with pytest.raises(ValueError, match="only a rented item"):
        NewPlanGear(
            display_name="Tripod",
            gear_type="other",
            gear_source="borrowed",
            rental_cost=5,
            rental_currency="USD",
        )


def test_the_owned_choices_leave_out_archived_items_and_items_already_on_the_plan(
    plan_gear_service: PlanGearService,
) -> None:
    """The Add item form never offers what the service would refuse."""
    plan_gear_service.add_plan_gear(
        plan_id=PLAN_ID,
        person_id=PERSON_ID,
        new_plan_gear=NewPlanGear(
            item_id=FITTING_LENS_ITEM_ID,
            display_name="Sony FE 24-70mm f/2.8 GM",
            gear_type="lens",
            gear_source="owned",
        ),
    )

    owned_gear_choices = plan_gear_service.list_owned_gear_choices(
        plan_id=PLAN_ID, person_id=PERSON_ID
    )

    assert [choice.display_name for choice in owned_gear_choices] == [
        "Sony A7 IV",
        "Sony Old Adapted 28mm",
    ]
