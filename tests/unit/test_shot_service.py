"""Checks that `ShotService` keeps a plan's shots and setups in order and honors the person's choices.

A fake database keeps the shot, setup, picture, and kit rows in memory, so no
Postgres is needed. The real `PlanGearService` reads and changes the kit rows
of that same fake database, so a test can dismiss a kit item and then read the
shots. A wrong rule here would show another plan's gear or setup on a shot,
link a shot to gear the person dismissed or removed, leave a shot pointing at
such gear, store the same shot twice, suggest a shot the person removed, save
a drag built from an out-of-date list, lose a shot when its setup is deleted,
or give a shot a scheduled time (a shot holds creative data only; its time
lives in the timeline). The fake does not model the SQL that also marks a
removed shot's timeline blocks `removed`, because the timeline rows are not
part of this fake database; that rule lives in `planner.set_shot_status`.
"""

import io
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID, uuid4

import pytest
from PIL import Image
from pydantic import ValidationError

from backend.bin.db_service import DbService
from backend.bin.uploaded_image import UnreadableImage
from backend.plan.plan_gear_service import PlanGearService
from backend.plan.shot_service import (
    ShotLocationNotFound,
    ShotNotFound,
    ShotRejected,
    ShotService,
    ShotSetupNotFound,
)
from backend.schemas.gear_models import GearInventory
from backend.schemas.plan_gear_models import PlanGear, PlanGearSuggestion
from backend.schemas.shot_models import (
    ArrangedShot,
    LocationGroupArrangement,
    NewShot,
    NewShotLocation,
    NewShotSetup,
    Shot,
    ShotArrangement,
    ShotGroupArrangement,
    ShotLocation,
    ShotLocationUpdate,
    ShotReferenceImage,
    ShotSetup,
    ShotSetupUpdate,
    ShotSuggestion,
    ShotUpdate,
)
from backend.user.gear_service import GearService
from tests.unit.stored_function_db_fake import StoredFunctionDbFake

PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a1")
OTHER_PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a2")
WIDE_LENS_GEAR_ID = UUID("00000000-0000-0000-0000-0000000000c1")
REFLECTOR_GEAR_ID = UUID("00000000-0000-0000-0000-0000000000c2")
SUGGESTED_SOFTBOX_GEAR_ID = UUID("00000000-0000-0000-0000-0000000000c3")
OTHER_PLAN_GEAR_ID = UUID("00000000-0000-0000-0000-0000000000c9")
NOW = datetime(year=2026, month=10, day=19, hour=12, tzinfo=UTC)


class EmptyInventoryGearService:
    """Stand-in for `GearService` for a person who owns nothing, so every kit item here is rented or borrowed."""

    def get_inventory(self, *, person_id: UUID) -> GearInventory:
        """Return an inventory with no cameras, lenses, or adapters."""
        del person_id
        return GearInventory()


def _plan_gear_row(
    *,
    plan_gear_id: UUID,
    plan_id: UUID,
    gear_type: str,
    display_name: str,
    plan_gear_status: str,
) -> PlanGear:
    """Build one rented kit row with no catalog item and no price."""
    return PlanGear(
        plan_gear_id=plan_gear_id,
        plan_id=plan_id,
        item_id=None,
        gear_type=gear_type,  # type: ignore[arg-type]
        display_name=display_name,
        gear_source="rented",
        rental_cost=None,
        rental_currency=None,
        plan_gear_status=plan_gear_status,  # type: ignore[arg-type]
        created_at=NOW,
    )


def _starting_kit_rows() -> list[PlanGear]:
    """Return the kit every test starts with.

    `PLAN_ID` has two accepted items (a wide lens and a reflector) and one
    item Claude suggested that the person has not answered (a softbox).
    `OTHER_PLAN_ID` has one accepted item, which no shot of `PLAN_ID` may use.
    """
    return [
        _plan_gear_row(
            plan_gear_id=WIDE_LENS_GEAR_ID,
            plan_id=PLAN_ID,
            gear_type="lens",
            display_name="Sigma 14mm f/1.8 Art",
            plan_gear_status="accepted",
        ),
        _plan_gear_row(
            plan_gear_id=REFLECTOR_GEAR_ID,
            plan_id=PLAN_ID,
            gear_type="other",
            display_name="5-in-1 reflector",
            plan_gear_status="accepted",
        ),
        _plan_gear_row(
            plan_gear_id=SUGGESTED_SOFTBOX_GEAR_ID,
            plan_id=PLAN_ID,
            gear_type="other",
            display_name="Octa softbox",
            plan_gear_status="suggested",
        ),
        _plan_gear_row(
            plan_gear_id=OTHER_PLAN_GEAR_ID,
            plan_id=OTHER_PLAN_ID,
            gear_type="lens",
            display_name="Not my lens",
            plan_gear_status="accepted",
        ),
    ]


class ShotDb(StoredFunctionDbFake):
    """Stand-in for `DbService` that keeps shot, setup, location, picture, and kit rows in memory.

    Each method is named after the stored function it fakes and follows the
    same rule as the SQL, so the service is tested against the real behavior.
    A shot's kit items are kept on the shot row itself (`plan_gear_ids`), the
    way the view `planner.shots` returns them.
    """

    def __init__(self) -> None:
        """Start with no shots, setups, locations, or pictures, and the starting kit."""
        self.shots: list[Shot] = []
        self.setups: list[ShotSetup] = []
        self.locations: list[ShotLocation] = []
        self.picture_bytes_by_shot_id: dict[UUID, bytes] = {}
        self.plan_gear_rows: list[PlanGear] = _starting_kit_rows()

    def list_plan_gear(self, *, plan_id: UUID) -> list[PlanGear]:
        """Return every kit row of the plan, removed ones included, oldest first, like the SQL."""
        return [
            plan_gear_row
            for plan_gear_row in self.plan_gear_rows
            if plan_gear_row.plan_id == plan_id
        ]

    def insert_plan_gear(self, **row_fields: object) -> PlanGear:
        """Store one kit row from the stored function's arguments and return it."""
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
        """Change the status of one kit row of the plan, or return None when there is none.

        A row that becomes `removed` is taken off every shot, like the trigger
        `tr_plan_gear_delete_shot_plan_gear_on_remove`. The shots stay.
        """
        for index, plan_gear_row in enumerate(self.plan_gear_rows):
            if plan_gear_row.plan_id != plan_id or plan_gear_row.plan_gear_id != plan_gear_id:
                continue
            changed_row = plan_gear_row.model_copy(
                update={"plan_gear_status": plan_gear_status}
            )
            self.plan_gear_rows[index] = changed_row
            if plan_gear_status == "removed":
                self._take_kit_item_off_every_shot(plan_gear_id=plan_gear_id)
            return changed_row
        return None

    def _take_kit_item_off_every_shot(self, *, plan_gear_id: UUID) -> None:
        """Delete one kit item from the kit list of every shot, keeping the order of the others."""
        for index, shot in enumerate(self.shots):
            remaining_plan_gear_ids = [
                planned_gear_id
                for planned_gear_id in shot.plan_gear_ids
                if planned_gear_id != plan_gear_id
            ]
            self.shots[index] = shot.model_copy(
                update={"plan_gear_ids": remaining_plan_gear_ids}
            )

    def list_shots(self, *, plan_id: UUID) -> list[Shot]:
        """Return the rows of the plan in display order: by setup, then by place in the setup."""
        setup_position_by_id = {
            setup.shot_setup_id: setup_position
            for setup_position, setup in enumerate(self.list_shot_setups(plan_id=plan_id))
        }
        unassigned_last = 1_000_000
        plan_shots = [shot for shot in self.shots if shot.plan_id == plan_id]
        return sorted(
            plan_shots,
            key=lambda shot: (
                setup_position_by_id.get(shot.shot_setup_id, unassigned_last),
                shot.sequence,
                shot.created_at,
            ),
        )

    def list_shot_locations(self, *, plan_id: UUID) -> list[ShotLocation]:
        """Return the locations of the plan in list order."""
        plan_locations = [location for location in self.locations if location.plan_id == plan_id]
        return sorted(plan_locations, key=lambda location: (location.sequence, location.created_at))

    def list_shot_setups(self, *, plan_id: UUID) -> list[ShotSetup]:
        """Return the setups of the plan location by location, with the setups that have no location last."""
        location_sequence_by_id = {
            location.shot_location_id: location.sequence
            for location in self.list_shot_locations(plan_id=plan_id)
        }
        no_location_last = 1_000_000
        plan_setups = [setup for setup in self.setups if setup.plan_id == plan_id]
        return sorted(
            plan_setups,
            key=lambda setup: (
                location_sequence_by_id.get(setup.shot_location_id, no_location_last),
                setup.sequence,
                setup.created_at,
            ),
        )

    def insert_shot_location(self, *, plan_id: UUID, location_name: str) -> ShotLocation:
        """Store a location at the end of the plan's locations and return it."""
        highest_sequence = max(
            (location.sequence for location in self.locations if location.plan_id == plan_id),
            default=0,
        )
        location = ShotLocation(
            shot_location_id=uuid4(),
            plan_id=plan_id,
            sequence=highest_sequence + 1,
            location_name=location_name,
            created_at=NOW + timedelta(seconds=len(self.locations)),
        )
        self.locations.append(location)
        return location

    def update_shot_location(
        self, *, plan_id: UUID, shot_location_id: UUID, location_name: str
    ) -> ShotLocation | None:
        """Rename one location, or return None when the plan has no such location."""
        for index, location in enumerate(self.locations):
            if location.plan_id == plan_id and location.shot_location_id == shot_location_id:
                renamed_location = location.model_copy(update={"location_name": location_name})
                self.locations[index] = renamed_location
                return renamed_location
        return None

    def delete_shot_location(
        self, *, plan_id: UUID, shot_location_id: UUID
    ) -> ShotLocation | None:
        """Delete the location and clear it from its setups, like the SQL."""
        deleted_location = next(
            (
                location
                for location in self.locations
                if location.plan_id == plan_id and location.shot_location_id == shot_location_id
            ),
            None,
        )
        if deleted_location is None:
            return None
        for index, setup in enumerate(self.setups):
            if setup.plan_id == plan_id and setup.shot_location_id == shot_location_id:
                self.setups[index] = setup.model_copy(update={"shot_location_id": None})
        self.locations.remove(deleted_location)
        return deleted_location

    def insert_shot(self, **row_fields: object) -> Shot:
        """Store a row at the end of its setup's shots and return it."""
        plan_id = cast(UUID, row_fields["plan_id"])
        shot_setup_id = cast(UUID | None, row_fields["shot_setup_id"])
        shot = Shot(
            shot_id=uuid4(),
            plan_id=plan_id,
            shot_setup_id=shot_setup_id,
            sequence=self._next_sequence_in_setup(plan_id=plan_id, shot_setup_id=shot_setup_id),
            title=cast(str, row_fields["title"]),
            description=cast(str | None, row_fields["description"]),
            shot_type=row_fields["shot_type"],  # type: ignore[arg-type]
            pose=cast(str | None, row_fields["pose"]),
            lighting=cast(str | None, row_fields["lighting"]),
            plan_gear_ids=cast(list[UUID], row_fields["plan_gear_ids"]),
            capture_status="planned",
            captured_at=None,
            shot_status=row_fields["shot_status"],  # type: ignore[arg-type]
            reference_image_updated_at=None,
            created_at=NOW + timedelta(seconds=len(self.shots)),
        )
        self.shots.append(shot)
        return shot

    def update_shot(self, *, plan_id: UUID, shot_id: UUID, **fields: object) -> Shot | None:
        """Write the editable fields of one shot, or return None when the plan has no such shot.

        A shot moved to another setup goes to the end of it, like the SQL.
        """
        changes = dict(fields)
        stored_shot = self._find_shot(plan_id=plan_id, shot_id=shot_id)
        if stored_shot is not None and changes["shot_setup_id"] != stored_shot.shot_setup_id:
            changes["sequence"] = self._next_sequence_in_setup(
                plan_id=plan_id, shot_setup_id=cast(UUID | None, changes["shot_setup_id"])
            )
        return self._change_shot(plan_id=plan_id, shot_id=shot_id, changes=changes)

    def set_shot_status(self, *, plan_id: UUID, shot_id: UUID, shot_status: str) -> Shot | None:
        """Change the review status of one shot, or return None."""
        return self._change_shot(
            plan_id=plan_id, shot_id=shot_id, changes={"shot_status": shot_status}
        )

    def set_shot_capture_status(
        self, *, plan_id: UUID, shot_id: UUID, capture_status: str
    ) -> Shot | None:
        """Change the capture status of one shot, stamping or clearing `captured_at`, or return None.

        Like the SQL, `captured_at` is the current time for `captured` and
        None for any other status.
        """
        return self._change_shot(
            plan_id=plan_id,
            shot_id=shot_id,
            changes={
                "capture_status": capture_status,
                "captured_at": NOW if capture_status == "captured" else None,
            },
        )

    def duplicate_shot(self, *, plan_id: UUID, shot_id: UUID) -> Shot | None:
        """Copy an accepted shot right below itself with its picture, like the SQL, or return None."""
        original_shot = self._find_shot(plan_id=plan_id, shot_id=shot_id)
        if original_shot is None or original_shot.shot_status != "accepted":
            return None
        later_shots_of_setup = [
            shot
            for shot in self.shots
            if shot.plan_id == plan_id
            and shot.shot_setup_id == original_shot.shot_setup_id
            and shot.sequence > original_shot.sequence
        ]
        for later_shot in later_shots_of_setup:
            self._change_shot(
                plan_id=plan_id,
                shot_id=later_shot.shot_id,
                changes={"sequence": later_shot.sequence + 1},
            )
        copied_shot = original_shot.model_copy(
            update={
                "shot_id": uuid4(),
                "sequence": original_shot.sequence + 1,
                "capture_status": "planned",
                "captured_at": None,
                "created_at": NOW + timedelta(seconds=len(self.shots)),
            }
        )
        self.shots.append(copied_shot)
        if shot_id in self.picture_bytes_by_shot_id:
            self.picture_bytes_by_shot_id[copied_shot.shot_id] = self.picture_bytes_by_shot_id[shot_id]
        return copied_shot

    def insert_shot_setup(
        self, *, plan_id: UUID, setup_name: str, shot_location_id: UUID | None
    ) -> ShotSetup:
        """Store a setup at the end of the plan's setups and return it."""
        highest_sequence = max(
            (setup.sequence for setup in self.setups if setup.plan_id == plan_id), default=0
        )
        setup = ShotSetup(
            shot_setup_id=uuid4(),
            plan_id=plan_id,
            shot_location_id=shot_location_id,
            sequence=highest_sequence + 1,
            setup_name=setup_name,
            created_at=NOW + timedelta(seconds=len(self.setups)),
        )
        self.setups.append(setup)
        return setup

    def duplicate_shot_setup(self, *, plan_id: UUID, shot_setup_id: UUID) -> ShotSetup | None:
        """Copy the setup right below itself with its accepted shots, like the SQL, or return None."""
        original_setup = next(
            (
                setup
                for setup in self.setups
                if setup.plan_id == plan_id and setup.shot_setup_id == shot_setup_id
            ),
            None,
        )
        if original_setup is None:
            return None
        for index, setup in enumerate(self.setups):
            if (
                setup.plan_id == plan_id
                and setup.shot_location_id == original_setup.shot_location_id
                and setup.sequence > original_setup.sequence
            ):
                self.setups[index] = setup.model_copy(update={"sequence": setup.sequence + 1})
        copied_setup = original_setup.model_copy(
            update={
                "shot_setup_id": uuid4(),
                "sequence": original_setup.sequence + 1,
                "created_at": NOW + timedelta(seconds=len(self.setups)),
            }
        )
        self.setups.append(copied_setup)
        accepted_shots_of_original = [
            shot
            for shot in self.list_shots(plan_id=plan_id)
            if shot.shot_setup_id == shot_setup_id and shot.shot_status == "accepted"
        ]
        for original_shot in accepted_shots_of_original:
            copied_shot = original_shot.model_copy(
                update={
                    "shot_id": uuid4(),
                    "shot_setup_id": copied_setup.shot_setup_id,
                    "capture_status": "planned",
                    "captured_at": None,
                    "created_at": NOW + timedelta(seconds=len(self.shots)),
                }
            )
            self.shots.append(copied_shot)
            if original_shot.shot_id in self.picture_bytes_by_shot_id:
                self.picture_bytes_by_shot_id[copied_shot.shot_id] = self.picture_bytes_by_shot_id[
                    original_shot.shot_id
                ]
        return copied_setup

    def update_shot_setup(
        self, *, plan_id: UUID, shot_setup_id: UUID, setup_name: str, shot_location_id: UUID | None
    ) -> ShotSetup | None:
        """Write the name and location of one setup, or return None when the plan has no such setup."""
        for index, setup in enumerate(self.setups):
            if setup.plan_id == plan_id and setup.shot_setup_id == shot_setup_id:
                changed_setup = setup.model_copy(
                    update={"setup_name": setup_name, "shot_location_id": shot_location_id}
                )
                self.setups[index] = changed_setup
                return changed_setup
        return None

    def delete_shot_setup(self, *, plan_id: UUID, shot_setup_id: UUID) -> ShotSetup | None:
        """Delete the setup and number its shots after the plan's unassigned shots, like the SQL."""
        deleted_setup = next(
            (
                setup
                for setup in self.setups
                if setup.plan_id == plan_id and setup.shot_setup_id == shot_setup_id
            ),
            None,
        )
        if deleted_setup is None:
            return None
        next_sequence = self._next_sequence_in_setup(plan_id=plan_id, shot_setup_id=None)
        shots_of_setup = [
            shot
            for shot in self.list_shots(plan_id=plan_id)
            if shot.shot_setup_id == shot_setup_id
        ]
        for shot in shots_of_setup:
            self._change_shot(
                plan_id=plan_id,
                shot_id=shot.shot_id,
                changes={"shot_setup_id": None, "sequence": next_sequence},
            )
            next_sequence += 1
        self.setups.remove(deleted_setup)
        return deleted_setup

    def arrange_shots(
        self,
        *,
        plan_id: UUID,
        location_layout: list[dict[str, object]],
        shot_layout: list[dict[str, object]],
    ) -> list[ArrangedShot]:
        """Number the locations, place each setup under its location, and number the shots, like the SQL.

        Like the stored function, it returns only the ids of the shots it placed.
        """
        for new_location_sequence, location_group in enumerate(location_layout, start=1):
            group_location_text = cast(str | None, location_group["shot_location_id"])
            group_location_id = None if group_location_text is None else UUID(group_location_text)
            for index, location in enumerate(self.locations):
                if location.plan_id == plan_id and location.shot_location_id == group_location_id:
                    self.locations[index] = location.model_copy(
                        update={"sequence": new_location_sequence}
                    )
            setup_id_texts = cast(list[str], location_group["setup_ids"])
            for new_setup_sequence, setup_id_text in enumerate(setup_id_texts, start=1):
                for index, setup in enumerate(self.setups):
                    if setup.plan_id == plan_id and setup.shot_setup_id == UUID(setup_id_text):
                        self.setups[index] = setup.model_copy(
                            update={
                                "shot_location_id": group_location_id,
                                "sequence": new_setup_sequence,
                            }
                        )
        moved_shots: list[ArrangedShot] = []
        for group in shot_layout:
            group_setup_text = cast(str | None, group["shot_setup_id"])
            group_setup_id = None if group_setup_text is None else UUID(group_setup_text)
            for place_in_group, shot_id_text in enumerate(cast(list[str], group["shot_ids"]), start=1):
                moved_shot = self._change_shot(
                    plan_id=plan_id,
                    shot_id=UUID(shot_id_text),
                    changes={"shot_setup_id": group_setup_id, "sequence": place_in_group},
                )
                if moved_shot is not None:
                    moved_shots.append(ArrangedShot(shot_id=moved_shot.shot_id))
        return moved_shots

    def upsert_shot_reference_image(
        self, *, plan_id: UUID, shot_id: UUID, image_bytes: bytes
    ) -> Shot | None:
        """Store the picture and stamp the shot, or return None when the plan has no such shot."""
        changed_shot = self._change_shot(
            plan_id=plan_id, shot_id=shot_id, changes={"reference_image_updated_at": NOW}
        )
        if changed_shot is not None:
            self.picture_bytes_by_shot_id[shot_id] = image_bytes
        return changed_shot

    def delete_shot_reference_image(self, *, plan_id: UUID, shot_id: UUID) -> Shot | None:
        """Delete the picture and clear the stamp, or return None when the plan has no such shot."""
        changed_shot = self._change_shot(
            plan_id=plan_id, shot_id=shot_id, changes={"reference_image_updated_at": None}
        )
        if changed_shot is not None:
            self.picture_bytes_by_shot_id.pop(shot_id, None)
        return changed_shot

    def get_shot_reference_image(
        self, *, plan_id: UUID, shot_id: UUID
    ) -> ShotReferenceImage | None:
        """Return the stored picture of a shot of the plan, or None."""
        if self._find_shot(plan_id=plan_id, shot_id=shot_id) is None:
            return None
        if shot_id not in self.picture_bytes_by_shot_id:
            return None
        return ShotReferenceImage(
            shot_id=shot_id,
            image_bytes=self.picture_bytes_by_shot_id[shot_id],
            updated_at=NOW,
        )

    def _next_sequence_in_setup(self, *, plan_id: UUID, shot_setup_id: UUID | None) -> int:
        """Return the place after the last shot of the setup, or of the unassigned shots when None."""
        highest_sequence = max(
            (
                shot.sequence
                for shot in self.shots
                if shot.plan_id == plan_id and shot.shot_setup_id == shot_setup_id
            ),
            default=0,
        )
        return highest_sequence + 1

    def _find_shot(self, *, plan_id: UUID, shot_id: UUID) -> Shot | None:
        """Return the row of the plan with this id, or None."""
        for shot in self.shots:
            if shot.plan_id == plan_id and shot.shot_id == shot_id:
                return shot
        return None

    def _change_shot(
        self, *, plan_id: UUID, shot_id: UUID, changes: dict[str, object]
    ) -> Shot | None:
        """Apply the changes to the matching row of the plan, or return None."""
        for index, shot in enumerate(self.shots):
            if shot.plan_id == plan_id and shot.shot_id == shot_id:
                changed_shot = shot.model_copy(update=changes)
                self.shots[index] = changed_shot
                return changed_shot
        return None


@pytest.fixture(name="shot_db")
def shot_db_fixture() -> ShotDb:
    """Return an empty fake database."""
    return ShotDb()


@pytest.fixture(name="plan_gear_service")
def plan_gear_service_fixture(shot_db: ShotDb) -> PlanGearService:
    """Return the real kit service over the same fake database as the shots."""
    return PlanGearService(
        db_service=cast(DbService, shot_db),
        gear_service=cast(GearService, EmptyInventoryGearService()),
    )


@pytest.fixture(name="shot_service")
def shot_service_fixture(shot_db: ShotDb, plan_gear_service: PlanGearService) -> ShotService:
    """Return the service over the fake database, reading the kit through the real kit service."""
    return ShotService(
        db_service=cast(DbService, shot_db),
        plan_gear_service=plan_gear_service,
    )


def _add_accepted_shot(
    *, shot_service: ShotService, title: str, shot_setup_id: UUID | None = None
) -> Shot:
    """Add an accepted shot by title, optionally in a setup."""
    return shot_service.add_shot(
        plan_id=PLAN_ID, new_shot=NewShot(title=title, shot_setup_id=shot_setup_id)
    )


def _add_setup(
    *, shot_service: ShotService, setup_name: str, shot_location_id: UUID | None = None
) -> ShotSetup:
    """Add a setup by name, optionally under a location."""
    return shot_service.add_shot_setup(
        plan_id=PLAN_ID,
        new_shot_setup=NewShotSetup(setup_name=setup_name, shot_location_id=shot_location_id),
    )


def _add_location(*, shot_service: ShotService, location_name: str) -> ShotLocation:
    """Add a location by name."""
    return shot_service.add_shot_location(
        plan_id=PLAN_ID, new_shot_location=NewShotLocation(location_name=location_name)
    )


def _suggestion(*, title: str, gear_display_names: list[str] | None = None) -> ShotSuggestion:
    """Return a suggestion of a shot by title."""
    return ShotSuggestion(
        title=title,
        gear_display_names=[] if gear_display_names is None else gear_display_names,
        reason="The sky is still lit and the lights are on.",
    )


def _arrangement(
    *,
    location_groups: list[tuple[UUID | None, list[ShotSetup]]],
    groups: list[tuple[UUID | None, list[Shot]]],
) -> ShotArrangement:
    """Build a drag request from, for each location, its setups in order and, for each setup, its shots in order."""
    return ShotArrangement(
        location_groups=[
            LocationGroupArrangement(
                shot_location_id=group_location_id,
                setup_ids=[setup.shot_setup_id for setup in group_setups],
            )
            for group_location_id, group_setups in location_groups
        ],
        shot_groups=[
            ShotGroupArrangement(
                shot_setup_id=group_setup_id,
                shot_ids=[shot.shot_id for shot in group_shots],
            )
            for group_setup_id, group_shots in groups
        ],
    )


def _small_png_bytes() -> bytes:
    """Return the bytes of a real 4 by 4 PNG, so Pillow can open it."""
    png_buffer = io.BytesIO()
    Image.new(mode="RGB", size=(4, 4), color=(200, 100, 50)).save(fp=png_buffer, format="PNG")
    return png_buffer.getvalue()


def test_a_shot_the_person_adds_goes_to_the_end_of_the_list_already_accepted(
    shot_service: ShotService,
) -> None:
    """A new shot never lands between shots the person already ordered."""
    first_shot = _add_accepted_shot(shot_service=shot_service, title="Skyline from the pier")
    second_shot = _add_accepted_shot(shot_service=shot_service, title="Portrait on the stairs")

    assert (first_shot.sequence, second_shot.sequence) == (1, 2)
    assert second_shot.shot_status == "accepted"
    assert second_shot.capture_status == "planned"


def test_a_shot_added_to_a_setup_is_numbered_inside_that_setup(shot_service: ShotService) -> None:
    """Each setup counts its own shots from 1, so a new shot lands at the end of its setup."""
    natural_light = _add_setup(shot_service=shot_service, setup_name="Natural light")
    backlit_sunset = _add_setup(shot_service=shot_service, setup_name="Backlit sunset")
    _add_accepted_shot(
        shot_service=shot_service, title="Establishing", shot_setup_id=natural_light.shot_setup_id
    )

    first_backlit_shot = _add_accepted_shot(
        shot_service=shot_service, title="Silhouette", shot_setup_id=backlit_sunset.shot_setup_id
    )
    second_natural_shot = _add_accepted_shot(
        shot_service=shot_service, title="Against the skyline", shot_setup_id=natural_light.shot_setup_id
    )

    assert first_backlit_shot.sequence == 1
    assert second_natural_shot.sequence == 2


def test_a_shot_may_name_several_kit_items_of_the_same_plan(shot_service: ShotService) -> None:
    """A shot may need a lens and a reflector, and keeps them in the order they were picked."""
    stored_shot = shot_service.add_shot(
        plan_id=PLAN_ID,
        new_shot=NewShot(
            title="Wide skyline", plan_gear_ids=[REFLECTOR_GEAR_ID, WIDE_LENS_GEAR_ID]
        ),
    )

    assert stored_shot.plan_gear_ids == [REFLECTOR_GEAR_ID, WIDE_LENS_GEAR_ID]


def test_a_kit_item_named_twice_is_stored_once(shot_service: ShotService) -> None:
    """Two tabs or a repeated name must not print the same item twice on a card."""
    stored_shot = shot_service.add_shot(
        plan_id=PLAN_ID,
        new_shot=NewShot(
            title="Wide skyline", plan_gear_ids=[WIDE_LENS_GEAR_ID, WIDE_LENS_GEAR_ID]
        ),
    )

    assert stored_shot.plan_gear_ids == [WIDE_LENS_GEAR_ID]


def test_editing_the_kit_items_replaces_the_stored_list(shot_service: ShotService) -> None:
    """The edit form sends the whole list, so a dropped item leaves the shot."""
    stored_shot = shot_service.add_shot(
        plan_id=PLAN_ID,
        new_shot=NewShot(
            title="Wide skyline", plan_gear_ids=[WIDE_LENS_GEAR_ID, REFLECTOR_GEAR_ID]
        ),
    )

    changed_shot = shot_service.update_shot(
        plan_id=PLAN_ID,
        shot_id=stored_shot.shot_id,
        shot_update=ShotUpdate(plan_gear_ids=[REFLECTOR_GEAR_ID]),
    )

    assert changed_shot.plan_gear_ids == [REFLECTOR_GEAR_ID]


def test_a_shot_naming_a_kit_item_of_another_plan_is_refused(shot_service: ShotService) -> None:
    """A shot that pointed at another plan's gear would show that gear here."""
    with pytest.raises(ShotRejected):
        shot_service.add_shot(
            plan_id=PLAN_ID,
            new_shot=NewShot(
                title="Wide skyline",
                plan_gear_ids=[WIDE_LENS_GEAR_ID, OTHER_PLAN_GEAR_ID],
            ),
        )


def test_a_shot_may_name_an_accepted_kit_item_and_one_still_waiting_for_the_person(
    shot_service: ShotService,
) -> None:
    """A suggested kit item is linkable, so a shot can plan gear Claude proposed before the person answers."""
    stored_shot = shot_service.add_shot(
        plan_id=PLAN_ID,
        new_shot=NewShot(
            title="Soft portrait",
            plan_gear_ids=[SUGGESTED_SOFTBOX_GEAR_ID, WIDE_LENS_GEAR_ID],
        ),
    )

    assert stored_shot.plan_gear_ids == [SUGGESTED_SOFTBOX_GEAR_ID, WIDE_LENS_GEAR_ID]


@pytest.mark.parametrize(
    argnames="removed_plan_gear_id",
    argvalues=[SUGGESTED_SOFTBOX_GEAR_ID, WIDE_LENS_GEAR_ID],
    ids=["dismissed suggestion", "removed accepted item"],
)
def test_a_shot_naming_a_kit_item_the_person_dismissed_or_removed_is_refused(
    shot_service: ShotService,
    plan_gear_service: PlanGearService,
    removed_plan_gear_id: UUID,
) -> None:
    """The person said the shoot does not use the item, so no shot may plan it."""
    plan_gear_service.set_plan_gear_status(
        plan_id=PLAN_ID, plan_gear_id=removed_plan_gear_id, plan_gear_status="removed"
    )

    with pytest.raises(ShotRejected, match="kit item is not on this plan"):
        shot_service.add_shot(
            plan_id=PLAN_ID,
            new_shot=NewShot(title="Soft portrait", plan_gear_ids=[removed_plan_gear_id]),
        )


@pytest.mark.parametrize(
    argnames="removed_plan_gear_id",
    argvalues=[SUGGESTED_SOFTBOX_GEAR_ID, WIDE_LENS_GEAR_ID],
    ids=["dismissed suggestion", "removed accepted item"],
)
def test_dismissing_or_removing_a_kit_item_takes_it_off_its_shots_and_keeps_the_shots(
    shot_service: ShotService,
    plan_gear_service: PlanGearService,
    removed_plan_gear_id: UUID,
) -> None:
    """A shot never points at gear that is off the kit list, and it does not disappear with the gear."""
    stored_shot = shot_service.add_shot(
        plan_id=PLAN_ID,
        new_shot=NewShot(
            title="Soft portrait",
            plan_gear_ids=[WIDE_LENS_GEAR_ID, SUGGESTED_SOFTBOX_GEAR_ID, REFLECTOR_GEAR_ID],
        ),
    )

    plan_gear_service.set_plan_gear_status(
        plan_id=PLAN_ID, plan_gear_id=removed_plan_gear_id, plan_gear_status="removed"
    )

    shots_after_removal = shot_service.list_shot_list(plan_id=PLAN_ID).shots
    assert [shot.shot_id for shot in shots_after_removal] == [stored_shot.shot_id]
    expected_plan_gear_ids = [
        planned_gear_id
        for planned_gear_id in stored_shot.plan_gear_ids
        if planned_gear_id != removed_plan_gear_id
    ]
    assert shots_after_removal[0].plan_gear_ids == expected_plan_gear_ids


def test_accepting_a_suggested_kit_item_keeps_it_on_its_shots(
    shot_service: ShotService, plan_gear_service: PlanGearService
) -> None:
    """Accepting only confirms the item, so the shots that planned it while it waited keep it."""
    stored_shot = shot_service.add_shot(
        plan_id=PLAN_ID,
        new_shot=NewShot(title="Soft portrait", plan_gear_ids=[SUGGESTED_SOFTBOX_GEAR_ID]),
    )

    plan_gear_service.set_plan_gear_status(
        plan_id=PLAN_ID, plan_gear_id=SUGGESTED_SOFTBOX_GEAR_ID, plan_gear_status="accepted"
    )

    shots_after_accept = shot_service.list_shot_list(plan_id=PLAN_ID).shots
    assert shots_after_accept[0].shot_id == stored_shot.shot_id
    assert shots_after_accept[0].plan_gear_ids == [SUGGESTED_SOFTBOX_GEAR_ID]


def test_a_shot_naming_a_setup_of_another_plan_is_refused(
    shot_service: ShotService, shot_db: ShotDb
) -> None:
    """A shot under another plan's setup would appear under that plan's heading."""
    other_plans_setup = shot_db.insert_shot_setup(
        plan_id=OTHER_PLAN_ID, setup_name="Not mine", shot_location_id=None
    )

    with pytest.raises(ShotRejected, match="setup is not on this plan"):
        shot_service.add_shot(
            plan_id=PLAN_ID,
            new_shot=NewShot(title="Skyline", shot_setup_id=other_plans_setup.shot_setup_id),
        )


def test_an_edit_changes_only_the_fields_that_were_sent(shot_service: ShotService) -> None:
    """Sending only the title keeps the stored pose and lighting."""
    stored_shot = shot_service.add_shot(
        plan_id=PLAN_ID,
        new_shot=NewShot(
            title="Skyline",
            pose="Hands in pockets",
            lighting="Backlit",
        ),
    )

    edited_shot = shot_service.update_shot(
        plan_id=PLAN_ID,
        shot_id=stored_shot.shot_id,
        shot_update=ShotUpdate.model_validate({"title": "Skyline from the pier"}),
    )

    assert edited_shot.title == "Skyline from the pier"
    assert edited_shot.pose == "Hands in pockets"
    assert edited_shot.lighting == "Backlit"


def test_an_edit_that_sends_null_clears_the_field(shot_service: ShotService) -> None:
    """Sending the lighting as null clears it, not "leave it", and the other fields stay."""
    stored_shot = shot_service.add_shot(
        plan_id=PLAN_ID,
        new_shot=NewShot(title="Skyline", lighting="Backlit", pose="Seated"),
    )

    edited_shot = shot_service.update_shot(
        plan_id=PLAN_ID,
        shot_id=stored_shot.shot_id,
        shot_update=ShotUpdate.model_validate({"lighting": None}),
    )

    assert edited_shot.lighting is None
    assert edited_shot.pose == "Seated"


def test_an_edit_sets_the_pose_and_lighting_without_touching_the_title(
    shot_service: ShotService,
) -> None:
    """The creative fields are editable on their own, and an edit sends no time."""
    stored_shot = _add_accepted_shot(shot_service=shot_service, title="Skyline")

    edited_shot = shot_service.update_shot(
        plan_id=PLAN_ID,
        shot_id=stored_shot.shot_id,
        shot_update=ShotUpdate(pose="Looking away", lighting="Rim light"),
    )

    assert edited_shot.pose == "Looking away"
    assert edited_shot.lighting == "Rim light"
    assert edited_shot.title == "Skyline"


def test_an_edit_sets_the_shot_type(shot_service: ShotService) -> None:
    """The framing preset is an editable field and keeps the title it was not sent with."""
    stored_shot = _add_accepted_shot(shot_service=shot_service, title="Skyline")

    edited_shot = shot_service.update_shot(
        plan_id=PLAN_ID,
        shot_id=stored_shot.shot_id,
        shot_update=ShotUpdate.model_validate({"shot_type": "wide"}),
    )

    assert edited_shot.shot_type == "wide"
    assert edited_shot.title == "Skyline"


def test_an_edit_that_moves_a_shot_to_another_setup_puts_it_at_the_end_of_that_setup(
    shot_service: ShotService,
) -> None:
    """A moved shot must not take the place of a shot already in the target setup."""
    natural_light = _add_setup(shot_service=shot_service, setup_name="Natural light")
    _add_accepted_shot(
        shot_service=shot_service, title="First", shot_setup_id=natural_light.shot_setup_id
    )
    loose_shot = _add_accepted_shot(shot_service=shot_service, title="Loose")

    moved_shot = shot_service.update_shot(
        plan_id=PLAN_ID,
        shot_id=loose_shot.shot_id,
        shot_update=ShotUpdate(shot_setup_id=natural_light.shot_setup_id),
    )

    assert moved_shot.shot_setup_id == natural_light.shot_setup_id
    assert moved_shot.sequence == 2


def test_an_edit_cannot_clear_the_title(shot_service: ShotService) -> None:
    """A shot with no title would be a blank row."""
    stored_shot = _add_accepted_shot(shot_service=shot_service, title="Skyline")

    with pytest.raises(ShotRejected):
        shot_service.update_shot(
            plan_id=PLAN_ID,
            shot_id=stored_shot.shot_id,
            shot_update=ShotUpdate.model_validate({"title": None}),
        )


def test_an_edit_of_a_shot_of_another_plan_is_reported_as_missing(
    shot_service: ShotService,
) -> None:
    """A shot id from plan A in plan B's URL changes nothing."""
    stored_shot = _add_accepted_shot(shot_service=shot_service, title="Skyline")

    with pytest.raises(ShotNotFound):
        shot_service.update_shot(
            plan_id=OTHER_PLAN_ID,
            shot_id=stored_shot.shot_id,
            shot_update=ShotUpdate(title="Hijacked"),
        )


def test_the_shots_tab_list_leaves_removed_shots_out(shot_service: ShotService) -> None:
    """A removed row stays stored for Claude, but the screen does not draw it."""
    stored_shot = _add_accepted_shot(shot_service=shot_service, title="Skyline")
    shot_service.set_shot_status(
        plan_id=PLAN_ID, shot_id=stored_shot.shot_id, shot_status="removed"
    )

    assert shot_service.list_shots(plan_id=PLAN_ID) == []


def test_the_capture_status_is_set_without_touching_the_review_status(
    shot_service: ShotService,
) -> None:
    """Marking a shot captured on the shoot day does not change that the person accepted it."""
    stored_shot = _add_accepted_shot(shot_service=shot_service, title="Skyline")

    captured_shot = shot_service.set_capture_status(
        plan_id=PLAN_ID, shot_id=stored_shot.shot_id, capture_status="captured"
    )

    assert captured_shot.capture_status == "captured"
    assert captured_shot.shot_status == "accepted"


def test_marking_a_shot_captured_stamps_when_and_planned_again_clears_it(
    shot_service: ShotService,
) -> None:
    """`captured_at` records what happened, and only the `captured` status keeps it."""
    stored_shot = _add_accepted_shot(shot_service=shot_service, title="Skyline")
    assert stored_shot.captured_at is None

    captured_shot = shot_service.set_capture_status(
        plan_id=PLAN_ID, shot_id=stored_shot.shot_id, capture_status="captured"
    )
    skipped_shot = shot_service.set_capture_status(
        plan_id=PLAN_ID, shot_id=stored_shot.shot_id, capture_status="skipped"
    )

    assert captured_shot.captured_at == NOW
    assert skipped_shot.captured_at is None


def test_the_capture_status_of_a_shot_of_another_plan_is_reported_as_missing(
    shot_service: ShotService,
) -> None:
    """A shot id from plan A in plan B's URL changes nothing."""
    stored_shot = _add_accepted_shot(shot_service=shot_service, title="Skyline")

    with pytest.raises(ShotNotFound):
        shot_service.set_capture_status(
            plan_id=OTHER_PLAN_ID, shot_id=stored_shot.shot_id, capture_status="skipped"
        )


def test_a_duplicate_lands_right_below_the_original_in_the_same_setup(
    shot_service: ShotService,
) -> None:
    """The later shots of the setup move down one place, so the copy sits next to its original."""
    natural_light_setup = _add_setup(shot_service=shot_service, setup_name="Natural light")
    first_shot = _add_accepted_shot(
        shot_service=shot_service, title="Skyline", shot_setup_id=natural_light_setup.shot_setup_id
    )
    _add_accepted_shot(
        shot_service=shot_service, title="Pier", shot_setup_id=natural_light_setup.shot_setup_id
    )

    copied_shot = shot_service.duplicate_shot(plan_id=PLAN_ID, shot_id=first_shot.shot_id)

    shown_titles = [shot.title for shot in shot_service.list_shots(plan_id=PLAN_ID)]
    assert shown_titles == ["Skyline", "Skyline", "Pier"]
    assert copied_shot.shot_id != first_shot.shot_id
    assert copied_shot.shot_setup_id == natural_light_setup.shot_setup_id
    assert copied_shot.shot_status == "accepted"


def test_a_duplicate_starts_planned_and_has_its_own_copy_of_the_picture(
    shot_service: ShotService,
) -> None:
    """The copy has not been taken yet, and removing one picture leaves the other in place."""
    original_shot = _add_accepted_shot(shot_service=shot_service, title="Skyline")
    shot_service.set_reference_image(
        plan_id=PLAN_ID, shot_id=original_shot.shot_id, uploaded_image_bytes=_small_png_bytes()
    )
    shot_service.set_capture_status(
        plan_id=PLAN_ID, shot_id=original_shot.shot_id, capture_status="captured"
    )

    copied_shot = shot_service.duplicate_shot(plan_id=PLAN_ID, shot_id=original_shot.shot_id)
    shot_service.remove_reference_image(plan_id=PLAN_ID, shot_id=original_shot.shot_id)

    assert copied_shot.capture_status == "planned"
    assert copied_shot.reference_image_url is not None
    copied_image = shot_service.get_reference_image(plan_id=PLAN_ID, shot_id=copied_shot.shot_id)
    assert copied_image.image_bytes[:3] == b"\xff\xd8\xff"


def test_a_suggestion_or_a_shot_of_another_plan_is_not_duplicated(
    shot_service: ShotService,
) -> None:
    """Only an accepted shot of the plan in the URL is copied."""
    accepted_shot = _add_accepted_shot(shot_service=shot_service, title="Skyline")
    shot_service.suggest_shots(plan_id=PLAN_ID, suggestions=[_suggestion(title="Pier at dusk")])
    suggested_shot = next(
        shot for shot in shot_service.list_shots(plan_id=PLAN_ID) if shot.shot_status == "suggested"
    )

    with pytest.raises(ShotNotFound):
        shot_service.duplicate_shot(plan_id=PLAN_ID, shot_id=suggested_shot.shot_id)
    with pytest.raises(ShotNotFound):
        shot_service.duplicate_shot(plan_id=OTHER_PLAN_ID, shot_id=accepted_shot.shot_id)


def test_setups_are_added_at_the_end_in_order(shot_service: ShotService) -> None:
    """The second setup gets place 2, which the screen shows as letter B."""
    rooftop = _add_location(shot_service=shot_service, location_name="Rooftop")
    first_setup = _add_setup(
        shot_service=shot_service,
        setup_name="Natural light",
        shot_location_id=rooftop.shot_location_id,
    )
    second_setup = _add_setup(shot_service=shot_service, setup_name="Backlit sunset")

    shot_list = shot_service.list_shot_list(plan_id=PLAN_ID)

    assert [setup.shot_setup_id for setup in shot_list.setups] == [
        first_setup.shot_setup_id,
        second_setup.shot_setup_id,
    ]
    assert (first_setup.sequence, second_setup.sequence) == (1, 2)
    assert first_setup.shot_location_id == rooftop.shot_location_id


def test_a_setup_edit_keeps_the_field_that_was_not_sent(shot_service: ShotService) -> None:
    """Renaming a setup does not take it out of its location."""
    rooftop = _add_location(shot_service=shot_service, location_name="Rooftop")
    stored_setup = _add_setup(
        shot_service=shot_service,
        setup_name="Natural light",
        shot_location_id=rooftop.shot_location_id,
    )

    renamed_setup = shot_service.update_shot_setup(
        plan_id=PLAN_ID,
        shot_setup_id=stored_setup.shot_setup_id,
        shot_setup_update=ShotSetupUpdate.model_validate({"setup_name": "Open shade"}),
    )

    assert renamed_setup.setup_name == "Open shade"
    assert renamed_setup.shot_location_id == rooftop.shot_location_id


def test_a_setup_edit_that_sends_a_null_location_takes_it_out_of_its_location(
    shot_service: ShotService,
) -> None:
    """Sending the location as null means "no location", not "leave it"."""
    rooftop = _add_location(shot_service=shot_service, location_name="Rooftop")
    stored_setup = _add_setup(
        shot_service=shot_service,
        setup_name="Natural light",
        shot_location_id=rooftop.shot_location_id,
    )

    edited_setup = shot_service.update_shot_setup(
        plan_id=PLAN_ID,
        shot_setup_id=stored_setup.shot_setup_id,
        shot_setup_update=ShotSetupUpdate.model_validate({"shot_location_id": None}),
    )

    assert edited_setup.shot_location_id is None
    assert edited_setup.setup_name == "Natural light"


def test_a_setup_edit_moves_the_setup_to_another_location(shot_service: ShotService) -> None:
    """Changing the location is how a setup moves between places."""
    rooftop = _add_location(shot_service=shot_service, location_name="Rooftop")
    harbor = _add_location(shot_service=shot_service, location_name="Harbor")
    stored_setup = _add_setup(
        shot_service=shot_service,
        setup_name="Natural light",
        shot_location_id=rooftop.shot_location_id,
    )

    edited_setup = shot_service.update_shot_setup(
        plan_id=PLAN_ID,
        shot_setup_id=stored_setup.shot_setup_id,
        shot_setup_update=ShotSetupUpdate(shot_location_id=harbor.shot_location_id),
    )

    assert edited_setup.shot_location_id == harbor.shot_location_id


def test_a_setup_naming_a_location_of_another_plan_is_refused(
    shot_service: ShotService, shot_db: ShotDb
) -> None:
    """A setup under another plan's location would appear under that plan's heading."""
    other_plans_location = shot_db.insert_shot_location(
        plan_id=OTHER_PLAN_ID, location_name="Not mine"
    )
    stored_setup = _add_setup(shot_service=shot_service, setup_name="Natural light")

    with pytest.raises(ShotRejected, match="location is not on this plan"):
        _add_setup(
            shot_service=shot_service,
            setup_name="Backlit sunset",
            shot_location_id=other_plans_location.shot_location_id,
        )
    with pytest.raises(ShotRejected, match="location is not on this plan"):
        shot_service.update_shot_setup(
            plan_id=PLAN_ID,
            shot_setup_id=stored_setup.shot_setup_id,
            shot_setup_update=ShotSetupUpdate(
                shot_location_id=other_plans_location.shot_location_id
            ),
        )


def test_a_setup_edit_cannot_clear_the_name(shot_service: ShotService) -> None:
    """A setup with no name would be a blank heading."""
    stored_setup = _add_setup(shot_service=shot_service, setup_name="Natural light")

    with pytest.raises(ShotRejected):
        shot_service.update_shot_setup(
            plan_id=PLAN_ID,
            shot_setup_id=stored_setup.shot_setup_id,
            shot_setup_update=ShotSetupUpdate.model_validate({"setup_name": None}),
        )


def test_a_setup_of_another_plan_is_reported_as_missing(shot_service: ShotService) -> None:
    """A setup id from plan A in plan B's URL changes nothing."""
    stored_setup = _add_setup(shot_service=shot_service, setup_name="Natural light")

    with pytest.raises(ShotSetupNotFound):
        shot_service.update_shot_setup(
            plan_id=OTHER_PLAN_ID,
            shot_setup_id=stored_setup.shot_setup_id,
            shot_setup_update=ShotSetupUpdate(setup_name="Hijacked"),
        )
    with pytest.raises(ShotSetupNotFound):
        shot_service.delete_shot_setup(
            plan_id=OTHER_PLAN_ID, shot_setup_id=stored_setup.shot_setup_id
        )


def test_locations_are_added_at_the_end_in_order_and_may_hold_no_setup(
    shot_service: ShotService,
) -> None:
    """A place can be listed before anything is planned at it."""
    rooftop = _add_location(shot_service=shot_service, location_name="Rooftop")
    harbor = _add_location(shot_service=shot_service, location_name="Harbor")

    shot_list = shot_service.list_shot_list(plan_id=PLAN_ID)

    assert [location.shot_location_id for location in shot_list.locations] == [
        rooftop.shot_location_id,
        harbor.shot_location_id,
    ]
    assert (rooftop.sequence, harbor.sequence) == (1, 2)
    assert shot_list.setups == []


def test_setups_are_listed_location_by_location_with_unlocated_setups_last(
    shot_service: ShotService,
) -> None:
    """The screen's letters follow the order of the locations, not the order the setups were added."""
    rooftop = _add_location(shot_service=shot_service, location_name="Rooftop")
    harbor = _add_location(shot_service=shot_service, location_name="Harbor")
    unlocated_setup = _add_setup(shot_service=shot_service, setup_name="Anywhere")
    harbor_setup = _add_setup(
        shot_service=shot_service, setup_name="Pier", shot_location_id=harbor.shot_location_id
    )
    rooftop_setup = _add_setup(
        shot_service=shot_service, setup_name="Edge", shot_location_id=rooftop.shot_location_id
    )

    setups = shot_service.list_shot_list(plan_id=PLAN_ID).setups

    assert [setup.shot_setup_id for setup in setups] == [
        rooftop_setup.shot_setup_id,
        harbor_setup.shot_setup_id,
        unlocated_setup.shot_setup_id,
    ]


def test_renaming_a_location_keeps_its_setups_under_it(shot_service: ShotService) -> None:
    """The name is stored once on the location, so no setup changes."""
    rooftop = _add_location(shot_service=shot_service, location_name="Rooftop")
    stored_setup = _add_setup(
        shot_service=shot_service,
        setup_name="Natural light",
        shot_location_id=rooftop.shot_location_id,
    )

    renamed_location = shot_service.update_shot_location(
        plan_id=PLAN_ID,
        shot_location_id=rooftop.shot_location_id,
        shot_location_update=ShotLocationUpdate(location_name="Roof deck"),
    )

    assert renamed_location.location_name == "Roof deck"
    setups = shot_service.list_shot_list(plan_id=PLAN_ID).setups
    assert setups[0].shot_setup_id == stored_setup.shot_setup_id
    assert setups[0].shot_location_id == rooftop.shot_location_id


def test_deleting_a_location_keeps_its_setups_and_their_shots(shot_service: ShotService) -> None:
    """The person deleted the place, not the arrangements and shots planned there."""
    rooftop = _add_location(shot_service=shot_service, location_name="Rooftop")
    stored_setup = _add_setup(
        shot_service=shot_service,
        setup_name="Natural light",
        shot_location_id=rooftop.shot_location_id,
    )
    stored_shot = _add_accepted_shot(
        shot_service=shot_service, title="Skyline", shot_setup_id=stored_setup.shot_setup_id
    )

    shot_service.delete_shot_location(plan_id=PLAN_ID, shot_location_id=rooftop.shot_location_id)

    shot_list = shot_service.list_shot_list(plan_id=PLAN_ID)
    assert shot_list.locations == []
    assert [setup.shot_setup_id for setup in shot_list.setups] == [stored_setup.shot_setup_id]
    assert shot_list.setups[0].shot_location_id is None
    assert shot_list.shots[0].shot_id == stored_shot.shot_id
    assert shot_list.shots[0].shot_setup_id == stored_setup.shot_setup_id


def test_a_location_of_another_plan_is_reported_as_missing(shot_service: ShotService) -> None:
    """A location id from plan A in plan B's URL changes nothing."""
    rooftop = _add_location(shot_service=shot_service, location_name="Rooftop")

    with pytest.raises(ShotLocationNotFound):
        shot_service.update_shot_location(
            plan_id=OTHER_PLAN_ID,
            shot_location_id=rooftop.shot_location_id,
            shot_location_update=ShotLocationUpdate(location_name="Hijacked"),
        )
    with pytest.raises(ShotLocationNotFound):
        shot_service.delete_shot_location(
            plan_id=OTHER_PLAN_ID, shot_location_id=rooftop.shot_location_id
        )


def test_a_duplicated_setup_lands_right_below_the_original_under_the_same_location(
    shot_service: ShotService,
) -> None:
    """The later setups of the location move down one place, so the copy sits next to its original."""
    rooftop = _add_location(shot_service=shot_service, location_name="Rooftop")
    natural_light = _add_setup(
        shot_service=shot_service, setup_name="Natural light", shot_location_id=rooftop.shot_location_id
    )
    _add_setup(
        shot_service=shot_service, setup_name="Backlit sunset", shot_location_id=rooftop.shot_location_id
    )

    copied_setup = shot_service.duplicate_shot_setup(
        plan_id=PLAN_ID, shot_setup_id=natural_light.shot_setup_id
    )

    shown_names = [setup.setup_name for setup in shot_service.list_shot_list(plan_id=PLAN_ID).setups]
    assert shown_names == ["Natural light", "Natural light", "Backlit sunset"]
    assert copied_setup.shot_setup_id != natural_light.shot_setup_id
    assert copied_setup.shot_location_id == rooftop.shot_location_id


def test_a_duplicated_setup_copies_its_shots_as_planned_and_leaves_the_original_alone(
    shot_service: ShotService,
) -> None:
    """The copy starts untaken, even when the original shot was captured, and the original keeps its shots."""
    natural_light = _add_setup(shot_service=shot_service, setup_name="Natural light")
    original_shot = _add_accepted_shot(
        shot_service=shot_service, title="Skyline", shot_setup_id=natural_light.shot_setup_id
    )
    shot_service.set_capture_status(
        plan_id=PLAN_ID, shot_id=original_shot.shot_id, capture_status="captured"
    )
    copied_setup = shot_service.duplicate_shot_setup(
        plan_id=PLAN_ID, shot_setup_id=natural_light.shot_setup_id
    )

    shots_of_copy = [
        shot
        for shot in shot_service.list_shots(plan_id=PLAN_ID)
        if shot.shot_setup_id == copied_setup.shot_setup_id
    ]
    assert [shot.title for shot in shots_of_copy] == ["Skyline"]
    assert shots_of_copy[0].capture_status == "planned"
    assert shots_of_copy[0].shot_id != original_shot.shot_id
    original_titles = [
        shot.title
        for shot in shot_service.list_shots(plan_id=PLAN_ID)
        if shot.shot_setup_id == natural_light.shot_setup_id
    ]
    assert original_titles == ["Skyline"]


def test_a_setup_of_another_plan_is_not_duplicated(shot_service: ShotService) -> None:
    """A setup id from plan A in plan B's URL copies nothing."""
    stored_setup = _add_setup(shot_service=shot_service, setup_name="Natural light")

    with pytest.raises(ShotSetupNotFound):
        shot_service.duplicate_shot_setup(
            plan_id=OTHER_PLAN_ID, shot_setup_id=stored_setup.shot_setup_id
        )
    assert len(shot_service.list_shot_list(plan_id=PLAN_ID).setups) == 1


def test_deleting_a_setup_keeps_its_shots_as_unassigned_shots_after_the_existing_ones(
    shot_service: ShotService,
) -> None:
    """The person deleted the arrangement, not the pictures they planned."""
    natural_light = _add_setup(shot_service=shot_service, setup_name="Natural light")
    _add_accepted_shot(
        shot_service=shot_service, title="In setup one", shot_setup_id=natural_light.shot_setup_id
    )
    _add_accepted_shot(
        shot_service=shot_service, title="In setup two", shot_setup_id=natural_light.shot_setup_id
    )
    _add_accepted_shot(shot_service=shot_service, title="Already loose")

    shot_service.delete_shot_setup(plan_id=PLAN_ID, shot_setup_id=natural_light.shot_setup_id)

    shot_list = shot_service.list_shot_list(plan_id=PLAN_ID)
    assert shot_list.setups == []
    assert [shot.title for shot in shot_list.shots] == ["Already loose", "In setup one", "In setup two"]
    assert all(shot.shot_setup_id is None for shot in shot_list.shots)


def test_a_drag_moves_a_shot_into_another_setup_and_reorders_the_setups(
    shot_service: ShotService,
) -> None:
    """One request saves the setup order and each shot's setup and place."""
    natural_light = _add_setup(shot_service=shot_service, setup_name="Natural light")
    backlit_sunset = _add_setup(shot_service=shot_service, setup_name="Backlit sunset")
    establishing_shot = _add_accepted_shot(
        shot_service=shot_service, title="Establishing", shot_setup_id=natural_light.shot_setup_id
    )
    skyline_shot = _add_accepted_shot(
        shot_service=shot_service, title="Skyline", shot_setup_id=natural_light.shot_setup_id
    )
    silhouette_shot = _add_accepted_shot(
        shot_service=shot_service, title="Silhouette", shot_setup_id=backlit_sunset.shot_setup_id
    )

    shot_list = shot_service.arrange_shots(
        plan_id=PLAN_ID,
        shot_arrangement=_arrangement(
            location_groups=[(None, [backlit_sunset, natural_light])],
            groups=[
                (backlit_sunset.shot_setup_id, [silhouette_shot, skyline_shot]),
                (natural_light.shot_setup_id, [establishing_shot]),
                (None, []),
            ],
        ),
    )

    assert [setup.setup_name for setup in shot_list.setups] == ["Backlit sunset", "Natural light"]
    assert [shot.title for shot in shot_list.shots] == ["Silhouette", "Skyline", "Establishing"]
    assert shot_list.shots[1].shot_setup_id == backlit_sunset.shot_setup_id


def test_a_drag_moves_a_setup_into_another_location_with_its_shots(
    shot_service: ShotService,
) -> None:
    """The setup changes location and keeps its shots, and the old location keeps the rest."""
    rooftop = _add_location(shot_service=shot_service, location_name="Rooftop")
    harbor = _add_location(shot_service=shot_service, location_name="Harbor")
    natural_light = _add_setup(
        shot_service=shot_service, setup_name="Natural light", shot_location_id=rooftop.shot_location_id
    )
    backlit_sunset = _add_setup(
        shot_service=shot_service, setup_name="Backlit sunset", shot_location_id=rooftop.shot_location_id
    )
    skyline_shot = _add_accepted_shot(
        shot_service=shot_service, title="Skyline", shot_setup_id=natural_light.shot_setup_id
    )
    silhouette_shot = _add_accepted_shot(
        shot_service=shot_service, title="Silhouette", shot_setup_id=backlit_sunset.shot_setup_id
    )

    shot_list = shot_service.arrange_shots(
        plan_id=PLAN_ID,
        shot_arrangement=_arrangement(
            location_groups=[
                (rooftop.shot_location_id, [natural_light]),
                (harbor.shot_location_id, [backlit_sunset]),
                (None, []),
            ],
            groups=[
                (natural_light.shot_setup_id, [skyline_shot]),
                (backlit_sunset.shot_setup_id, [silhouette_shot]),
                (None, []),
            ],
        ),
    )

    location_by_setup_name = {setup.setup_name: setup.shot_location_id for setup in shot_list.setups}
    assert location_by_setup_name == {
        "Natural light": rooftop.shot_location_id,
        "Backlit sunset": harbor.shot_location_id,
    }
    assert shot_list.shots[1].shot_setup_id == backlit_sunset.shot_setup_id


def test_a_drag_reorders_the_locations_and_the_setups_follow_them(
    shot_service: ShotService,
) -> None:
    """Moving Harbor above Rooftop renumbers the locations, and the list shows Harbor's setups first."""
    rooftop = _add_location(shot_service=shot_service, location_name="Rooftop")
    harbor = _add_location(shot_service=shot_service, location_name="Harbor")
    natural_light = _add_setup(
        shot_service=shot_service, setup_name="Natural light", shot_location_id=rooftop.shot_location_id
    )
    backlit_sunset = _add_setup(
        shot_service=shot_service, setup_name="Backlit sunset", shot_location_id=harbor.shot_location_id
    )

    shot_list = shot_service.arrange_shots(
        plan_id=PLAN_ID,
        shot_arrangement=_arrangement(
            location_groups=[
                (harbor.shot_location_id, [backlit_sunset]),
                (rooftop.shot_location_id, [natural_light]),
                (None, []),
            ],
            groups=[(natural_light.shot_setup_id, []), (backlit_sunset.shot_setup_id, []), (None, [])],
        ),
    )

    assert [location.location_name for location in shot_list.locations] == ["Harbor", "Rooftop"]
    assert [setup.setup_name for setup in shot_list.setups] == ["Backlit sunset", "Natural light"]


def test_a_drag_that_leaves_out_a_location_is_refused(shot_service: ShotService) -> None:
    """Another tab added a location the screen has not loaded yet."""
    rooftop = _add_location(shot_service=shot_service, location_name="Rooftop")
    _add_location(shot_service=shot_service, location_name="Added in another tab")

    with pytest.raises(ShotRejected):
        shot_service.arrange_shots(
            plan_id=PLAN_ID,
            shot_arrangement=_arrangement(
                location_groups=[(rooftop.shot_location_id, []), (None, [])], groups=[(None, [])]
            ),
        )


def test_a_drag_that_names_a_setup_under_two_locations_is_refused(
    shot_service: ShotService,
) -> None:
    """A setup can be under one location only."""
    rooftop = _add_location(shot_service=shot_service, location_name="Rooftop")
    harbor = _add_location(shot_service=shot_service, location_name="Harbor")
    natural_light = _add_setup(
        shot_service=shot_service, setup_name="Natural light", shot_location_id=rooftop.shot_location_id
    )

    with pytest.raises(ShotRejected):
        shot_service.arrange_shots(
            plan_id=PLAN_ID,
            shot_arrangement=_arrangement(
                location_groups=[
                    (rooftop.shot_location_id, [natural_light]),
                    (harbor.shot_location_id, [natural_light]),
                ],
                groups=[(natural_light.shot_setup_id, [])],
            ),
        )


def test_a_drag_keeps_every_shot_id(shot_service: ShotService) -> None:
    """Moving a shot changes how it is numbered and never its permanent id."""
    first_shot = _add_accepted_shot(shot_service=shot_service, title="First")
    second_shot = _add_accepted_shot(shot_service=shot_service, title="Second")

    shot_list = shot_service.arrange_shots(
        plan_id=PLAN_ID,
        shot_arrangement=_arrangement(
            location_groups=[(None, [])], groups=[(None, [second_shot, first_shot])]
        ),
    )

    assert [shot.shot_id for shot in shot_list.shots] == [second_shot.shot_id, first_shot.shot_id]


def test_a_drag_built_from_an_out_of_date_list_is_refused(shot_service: ShotService) -> None:
    """Claude added a shot after the screen loaded, so the screen's order is missing it."""
    first_shot = _add_accepted_shot(shot_service=shot_service, title="First")
    _add_accepted_shot(shot_service=shot_service, title="Added by Claude meanwhile")

    with pytest.raises(ShotRejected):
        shot_service.arrange_shots(
            plan_id=PLAN_ID,
            shot_arrangement=_arrangement(location_groups=[(None, [])], groups=[(None, [first_shot])]),
        )


def test_a_drag_that_names_an_unknown_setup_is_refused(shot_service: ShotService) -> None:
    """Another tab deleted the setup the screen still shows."""
    only_shot = _add_accepted_shot(shot_service=shot_service, title="First")

    with pytest.raises(ShotRejected):
        shot_service.arrange_shots(
            plan_id=PLAN_ID,
            shot_arrangement=_arrangement(
                location_groups=[(None, [])], groups=[(uuid4(), [only_shot])]
            ),
        )


def test_a_drag_that_lists_a_shot_twice_is_refused(shot_service: ShotService) -> None:
    """A repeated id would give one shot two places."""
    only_shot = _add_accepted_shot(shot_service=shot_service, title="First")

    with pytest.raises(ShotRejected):
        shot_service.arrange_shots(
            plan_id=PLAN_ID,
            shot_arrangement=_arrangement(
                location_groups=[(None, [])], groups=[(None, [only_shot, only_shot])]
            ),
        )


def test_a_reference_image_is_stored_and_the_shot_points_at_it(shot_service: ShotService) -> None:
    """The returned shot carries the address the card loads, and the bytes are served by id."""
    stored_shot = _add_accepted_shot(shot_service=shot_service, title="Skyline")
    assert stored_shot.reference_image_url is None

    shot_with_image = shot_service.set_reference_image(
        plan_id=PLAN_ID, shot_id=stored_shot.shot_id, uploaded_image_bytes=_small_png_bytes()
    )
    stored_image = shot_service.get_reference_image(plan_id=PLAN_ID, shot_id=stored_shot.shot_id)

    assert shot_with_image.reference_image_url is not None
    assert f"/shots/{stored_shot.shot_id}/reference-image?v=" in shot_with_image.reference_image_url
    assert stored_image.image_bytes[:3] == b"\xff\xd8\xff"


def test_a_file_that_is_not_an_image_is_not_stored(shot_service: ShotService) -> None:
    """Pillow cannot open it, so the route can answer 422 instead of 500."""
    stored_shot = _add_accepted_shot(shot_service=shot_service, title="Skyline")

    with pytest.raises(UnreadableImage):
        shot_service.set_reference_image(
            plan_id=PLAN_ID, shot_id=stored_shot.shot_id, uploaded_image_bytes=b"not an image"
        )


def test_a_reference_image_of_a_shot_of_another_plan_is_reported_as_missing(
    shot_service: ShotService,
) -> None:
    """A shot id from plan A in plan B's URL stores and serves nothing."""
    stored_shot = _add_accepted_shot(shot_service=shot_service, title="Skyline")

    with pytest.raises(ShotNotFound):
        shot_service.set_reference_image(
            plan_id=OTHER_PLAN_ID,
            shot_id=stored_shot.shot_id,
            uploaded_image_bytes=_small_png_bytes(),
        )
    with pytest.raises(ShotNotFound):
        shot_service.get_reference_image(plan_id=OTHER_PLAN_ID, shot_id=stored_shot.shot_id)


def test_removing_a_reference_image_clears_the_address_and_the_stored_picture(
    shot_service: ShotService,
) -> None:
    """The card goes back to the placeholder, and the picture is no longer served."""
    stored_shot = _add_accepted_shot(shot_service=shot_service, title="Skyline")
    shot_service.set_reference_image(
        plan_id=PLAN_ID, shot_id=stored_shot.shot_id, uploaded_image_bytes=_small_png_bytes()
    )

    shot_without_image = shot_service.remove_reference_image(
        plan_id=PLAN_ID, shot_id=stored_shot.shot_id
    )

    assert shot_without_image.reference_image_url is None
    with pytest.raises(ShotNotFound):
        shot_service.get_reference_image(plan_id=PLAN_ID, shot_id=stored_shot.shot_id)


def test_a_suggestion_is_stored_with_status_suggested_and_the_named_kit_items(
    shot_service: ShotService,
) -> None:
    """Claude names the lens and the reflector, and the service finds each kit row, ignoring case and spacing."""
    suggestion_outcome = shot_service.suggest_shots(
        plan_id=PLAN_ID,
        suggestions=[
            _suggestion(
                title="Skyline at blue hour",
                gear_display_names=["sigma 14mm F/1.8 art", "5-IN-1 Reflector"],
            )
        ],
    )

    stored_shot = suggestion_outcome.stored_shots[0]
    assert stored_shot.shot_status == "suggested"
    assert stored_shot.plan_gear_ids == [WIDE_LENS_GEAR_ID, REFLECTOR_GEAR_ID]
    assert suggestion_outcome.unmatched_gear_notes == []


def test_a_suggestion_is_stored_unassigned_with_the_shot_type_claude_chose(
    shot_service: ShotService,
) -> None:
    """A suggestion that names no setup starts outside every setup, as before."""
    _add_setup(shot_service=shot_service, setup_name="Natural light")

    suggestion_outcome = shot_service.suggest_shots(
        plan_id=PLAN_ID,
        suggestions=[
            ShotSuggestion(
                title="Pier detail",
                shot_type="detail",
                reason="The wood grain catches low light.",
            )
        ],
    )

    stored_shot = suggestion_outcome.stored_shots[0]
    assert stored_shot.shot_setup_id is None
    assert stored_shot.shot_type == "detail"


def test_a_suggestion_naming_a_new_setup_and_location_adds_both_and_files_the_shot_under_them(
    shot_service: ShotService,
) -> None:
    """A plan built by Claude has no loose shots: each one sits in a setup under a location."""
    suggestion_outcome = shot_service.suggest_shots(
        plan_id=PLAN_ID,
        suggestions=[
            ShotSuggestion(
                title="Look one, full length",
                shot_setup_name="Look one",
                shot_location_name="Studio A",
                reason="The backdrop is clean.",
            ),
            ShotSuggestion(
                title="Look one, detail",
                shot_setup_name="look one",
                shot_location_name="studio a",
                reason="The jacket texture.",
            ),
        ],
    )

    shot_list = shot_service.list_shot_list(plan_id=PLAN_ID)
    assert [location.location_name for location in shot_list.locations] == ["Studio A"]
    assert [setup.setup_name for setup in shot_list.setups] == ["Look one"]
    assert shot_list.setups[0].shot_location_id == shot_list.locations[0].shot_location_id
    assert {shot.shot_setup_id for shot in suggestion_outcome.stored_shots} == {
        shot_list.setups[0].shot_setup_id
    }
    assert suggestion_outcome.created_group_notes == [
        "Added the location Studio A.",
        "Added the setup Look one.",
    ]


def test_a_suggestion_naming_a_setup_that_exists_joins_it_and_leaves_it_where_it_is(
    shot_service: ShotService,
) -> None:
    """The person arranged the setup under a location, so Claude cannot move it or add a copy."""
    rooftop = _add_location(shot_service=shot_service, location_name="Rooftop")
    natural_light = _add_setup(
        shot_service=shot_service, setup_name="Natural light", shot_location_id=rooftop.shot_location_id
    )

    suggestion_outcome = shot_service.suggest_shots(
        plan_id=PLAN_ID,
        suggestions=[
            ShotSuggestion(
                title="Roofline",
                shot_setup_name="natural light",
                shot_location_name="Studio A",
                reason="The edge of the roof leads the eye.",
            )
        ],
    )

    shot_list = shot_service.list_shot_list(plan_id=PLAN_ID)
    assert suggestion_outcome.stored_shots[0].shot_setup_id == natural_light.shot_setup_id
    assert [setup.shot_location_id for setup in shot_list.setups] == [rooftop.shot_location_id]
    assert [location.location_name for location in shot_list.locations] == ["Rooftop"]
    assert suggestion_outcome.created_group_notes == []


def test_a_suggestion_names_a_location_only_together_with_a_setup() -> None:
    """A shot sits under a location through its setup, so a location alone is refused."""
    with pytest.raises(ValidationError):
        ShotSuggestion(title="Roofline", shot_location_name="Rooftop", reason="The edge leads the eye.")


def test_a_suggestion_naming_a_kit_item_not_on_the_plan_is_stored_without_that_item(
    shot_service: ShotService,
) -> None:
    """The shot is still useful, so it keeps the items that were found and Claude is told about the one that was not."""
    suggestion_outcome = shot_service.suggest_shots(
        plan_id=PLAN_ID,
        suggestions=[
            _suggestion(
                title="Skyline", gear_display_names=["Canon RF 50mm", "5-in-1 reflector"]
            )
        ],
    )

    assert suggestion_outcome.stored_shots[0].plan_gear_ids == [REFLECTOR_GEAR_ID]
    assert "not on the plan's kit list" in suggestion_outcome.unmatched_gear_notes[0]


def test_a_suggested_shot_keeps_kit_claude_suggested_earlier_in_the_same_reply(
    shot_service: ShotService, plan_gear_service: PlanGearService
) -> None:
    """Claude calls suggest_plan_gear and then suggest_shots in one reply, before the person accepts the gear."""
    gear_outcome = plan_gear_service.suggest_plan_gear(
        plan_id=PLAN_ID,
        person_id=uuid4(),
        suggestions=[
            PlanGearSuggestion(
                display_name="Godox AD200 flash",
                gear_type="other",
                gear_source="rented",
                reason="Fills the shadows against the bright sky.",
            )
        ],
    )

    suggestion_outcome = shot_service.suggest_shots(
        plan_id=PLAN_ID,
        suggestions=[
            _suggestion(title="Flash portrait", gear_display_names=["godox ad200 flash"])
        ],
    )

    suggested_flash = gear_outcome.stored_gear[0]
    assert suggested_flash.plan_gear_status == "suggested"
    assert suggestion_outcome.stored_shots[0].plan_gear_ids == [suggested_flash.plan_gear_id]
    assert suggestion_outcome.unmatched_gear_notes == []


def test_a_suggestion_naming_a_kit_item_the_person_dismissed_is_stored_without_it(
    shot_service: ShotService, plan_gear_service: PlanGearService
) -> None:
    """A dismissed item is not linkable, so the shot is stored without it and Claude is told why."""
    plan_gear_service.set_plan_gear_status(
        plan_id=PLAN_ID, plan_gear_id=SUGGESTED_SOFTBOX_GEAR_ID, plan_gear_status="removed"
    )

    suggestion_outcome = shot_service.suggest_shots(
        plan_id=PLAN_ID,
        suggestions=[_suggestion(title="Soft portrait", gear_display_names=["Octa softbox"])],
    )

    assert suggestion_outcome.stored_shots[0].plan_gear_ids == []
    assert "Octa softbox is not on the plan's kit list" in suggestion_outcome.unmatched_gear_notes[0]


def test_a_suggestion_with_the_title_of_an_existing_shot_is_skipped(
    shot_service: ShotService,
) -> None:
    """Claude wording a title a little differently does not make a second row."""
    _add_accepted_shot(shot_service=shot_service, title="Skyline from the pier")

    suggestion_outcome = shot_service.suggest_shots(
        plan_id=PLAN_ID, suggestions=[_suggestion(title="skyline from the pier.")]
    )

    assert suggestion_outcome.stored_shots == []
    assert "already on the list" in suggestion_outcome.skipped_reasons[0]


def test_a_shot_the_person_removed_is_not_suggested_again(shot_service: ShotService) -> None:
    """Dismissing a suggestion means Claude does not offer it on the next message."""
    first_outcome = shot_service.suggest_shots(
        plan_id=PLAN_ID, suggestions=[_suggestion(title="Skyline")]
    )
    shot_service.set_shot_status(
        plan_id=PLAN_ID,
        shot_id=first_outcome.stored_shots[0].shot_id,
        shot_status="removed",
    )

    second_outcome = shot_service.suggest_shots(
        plan_id=PLAN_ID, suggestions=[_suggestion(title="Skyline")]
    )

    assert second_outcome.stored_shots == []
    assert "removed by the person" in second_outcome.skipped_reasons[0]


def test_the_context_text_lists_the_kit_and_every_shot_with_status_and_no_ids(
    shot_service: ShotService,
) -> None:
    """Claude reads names, notes, kit items, and statuses, never ids, a clock time, or a length."""
    stored_shot = shot_service.add_shot(
        plan_id=PLAN_ID,
        new_shot=NewShot(
            title="Wide skyline",
            pose="Hands in pockets",
            lighting="Backlit",
            plan_gear_ids=[WIDE_LENS_GEAR_ID, REFLECTOR_GEAR_ID],
        ),
    )

    context_text = shot_service.describe_shot_context(plan_id=PLAN_ID)

    assert "Sigma 14mm f/1.8 Art (lens, rented, accepted)" in context_text
    assert "Octa softbox (other, rented, suggested)" in context_text
    assert "Not my lens" not in context_text
    assert (
        "Wide skyline (pose: Hands in pockets, lighting: Backlit, "
        "kit items Sigma 14mm f/1.8 Art, 5-in-1 reflector, accepted)"
    ) in context_text
    assert str(stored_shot.shot_id) not in context_text
    assert "shoot window" not in context_text


def test_the_context_text_names_each_setup_and_the_setup_shot_type_and_capture_status_of_a_shot(
    shot_service: ShotService,
) -> None:
    """Claude plans around the arrangements the person made and what is already shot."""
    rooftop = _add_location(shot_service=shot_service, location_name="Rooftop")
    backlit_sunset = _add_setup(
        shot_service=shot_service,
        setup_name="Backlit sunset",
        shot_location_id=rooftop.shot_location_id,
    )
    stored_shot = shot_service.add_shot(
        plan_id=PLAN_ID,
        new_shot=NewShot(
            title="Golden hour silhouette",
            shot_setup_id=backlit_sunset.shot_setup_id,
            shot_type="close_up",
        ),
    )
    shot_service.set_capture_status(
        plan_id=PLAN_ID, shot_id=stored_shot.shot_id, capture_status="captured"
    )

    context_text = shot_service.describe_shot_context(plan_id=PLAN_ID)

    assert "- Rooftop" in context_text
    assert "- Backlit sunset at Rooftop" in context_text
    assert (
        "Golden hour silhouette (setup Backlit sunset, close_up, captured, accepted)"
        in context_text
    )
    assert str(backlit_sunset.shot_setup_id) not in context_text


def test_an_unscheduled_shot_can_be_created_edited_duplicated_and_removed(
    shot_service: ShotService,
) -> None:
    """A shot is valid with no timeline block at all: every shot-list action works without one."""
    stored_shot = _add_accepted_shot(shot_service=shot_service, title="Skyline")
    edited_shot = shot_service.update_shot(
        plan_id=PLAN_ID, shot_id=stored_shot.shot_id, shot_update=ShotUpdate(title="Pier")
    )
    copied_shot = shot_service.duplicate_shot(plan_id=PLAN_ID, shot_id=stored_shot.shot_id)
    removed_shot = shot_service.set_shot_status(
        plan_id=PLAN_ID, shot_id=stored_shot.shot_id, shot_status="removed"
    )

    assert edited_shot.title == "Pier"
    assert copied_shot.title == "Pier"
    assert removed_shot.shot_status == "removed"
    assert [shot.shot_id for shot in shot_service.list_shots(plan_id=PLAN_ID)] == [
        copied_shot.shot_id
    ]


def test_reordering_the_shot_list_changes_only_shot_list_fields(
    shot_service: ShotService,
) -> None:
    """A drag renumbers shots and never writes a note or any time, so it cannot rewrite a schedule."""
    first_shot = shot_service.add_shot(
        plan_id=PLAN_ID, new_shot=NewShot(title="First", pose="Seated")
    )
    second_shot = _add_accepted_shot(shot_service=shot_service, title="Second")

    shot_list = shot_service.arrange_shots(
        plan_id=PLAN_ID,
        shot_arrangement=_arrangement(
            location_groups=[(None, [])], groups=[(None, [second_shot, first_shot])]
        ),
    )

    assert [shot.title for shot in shot_list.shots] == ["Second", "First"]
    assert shot_list.shots[1].pose == "Seated"


def test_a_duplicate_keeps_the_creative_fields_and_starts_without_a_capture_time(
    shot_service: ShotService,
) -> None:
    """The copy is a new idea to plan, so it keeps the notes but not the capture stamp."""
    original_shot = shot_service.add_shot(
        plan_id=PLAN_ID,
        new_shot=NewShot(
            title="Skyline",
            pose="Seated",
            lighting="Rim light",
        ),
    )
    shot_service.set_capture_status(
        plan_id=PLAN_ID, shot_id=original_shot.shot_id, capture_status="captured"
    )

    copied_shot = shot_service.duplicate_shot(plan_id=PLAN_ID, shot_id=original_shot.shot_id)

    assert copied_shot.pose == "Seated"
    assert copied_shot.lighting == "Rim light"
    assert copied_shot.captured_at is None


def test_a_blank_pose_or_lighting_note_is_rejected_by_the_model() -> None:
    """Blank text would break the database check, so "no note" is None and never an empty string."""
    with pytest.raises(ValueError, match="at least 1 character"):
        NewShot(title="Skyline", pose="   ")
    with pytest.raises(ValueError, match="at least 1 character"):
        NewShot(title="Skyline", lighting="")


def test_a_suggestion_with_pose_and_lighting_is_stored_without_any_time_or_length(
    shot_service: ShotService,
) -> None:
    """Claude suggests the creative fields, and the person times the shot on the Shoot Day chart."""
    suggestion_outcome = shot_service.suggest_shots(
        plan_id=PLAN_ID,
        suggestions=[
            ShotSuggestion(
                title="Skyline",
                pose="Looking over the shoulder",
                lighting="Backlit by the sunset",
                reason="Warm light behind the city.",
            )
        ],
    )

    stored_shot = suggestion_outcome.stored_shots[0]
    assert stored_shot.pose == "Looking over the shoulder"
    assert stored_shot.lighting == "Backlit by the sunset"
    assert not hasattr(stored_shot, "shot_time")
    assert not hasattr(stored_shot, "estimated_duration_minutes")


def test_a_suggestion_that_still_sends_a_clock_time_is_not_accepted_as_a_time() -> None:
    """The old `shot_time` field is gone, so an extra key is ignored and never stored as a time."""
    suggestion = ShotSuggestion.model_validate(
        {"title": "Skyline", "shot_time": "17:30", "reason": "Warm."}
    )

    assert not hasattr(suggestion, "shot_time")


def test_a_blank_title_is_rejected_by_the_model() -> None:
    """The route answers 422 for it, and the tool answers Claude with an error."""
    with pytest.raises(ValueError, match="at least 1 character"):
        NewShot(title="   ")
