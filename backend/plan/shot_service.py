"""Own a plan's shot list: shots, the setups they are grouped in, the locations of the setups, shot pictures, and Claude's suggestions.

`ShotService` is the one owner of `planner.shot`, `planner.shot_setup`,
`planner.shot_location`, and `planner.shot_reference_image`. A shot is a picture
the photographer wants to come home with, described by creative data only
(title, notes, pose, lighting) and, optionally, the kit
items it uses. A setup is one arrangement of light, camera, and background that
several shots share. A location is a place the photographer will shoot at, and
setups are grouped under it; a location may hold no setup yet, so the person can
list the places first. They are one family because every move on the Shots tab
changes more than one of them: dragging a shot into another setup changes which
setup the shot is in and the order of two groups, and deleting a location
changes which location its setups are under. It serves two callers:

1. The Shots tab lists the locations, setups, and shots (`list_shot_list`),
   adds, renames, and deletes locations (`add_shot_location`,
   `update_shot_location`, `delete_shot_location`), adds, edits,
   copies, and deletes setups (`add_shot_setup`, `update_shot_setup`,
   `duplicate_shot_setup`, `delete_shot_setup`), adds, edits, and copies shots
   (`add_shot`, `update_shot`, `duplicate_shot`), accepts, dismisses, or removes one
   (`set_shot_status`), records how far a shot has got on the shoot day
   (`set_capture_status`), saves a drag (`arrange_shots`), and stores,
   removes, and reads a shot's reference picture (`set_reference_image`,
   `remove_reference_image`, `get_reference_image`).
2. The session tools read the kit and the existing shots
   (`describe_shot_context`) and store Claude's suggestions
   (`suggest_shots`). A suggestion is a row with status `suggested`, so
   nothing is on the shot list until the person presses Accept.

A shot may plan any kit item of its plan that is not removed: one the person
accepted, or one Claude suggested that the person has not answered yet. That
lets Claude suggest a lens and the shots that need it in the same reply. When
the person dismisses or removes the item, the trigger
`tr_plan_gear_delete_shot_plan_gear_on_remove` on `planner.plan_gear` takes it
off every shot, so this service never has to.

The number on a shot ("01"), the letter on a setup ("A"), and the number on a
location ("Location 01") are not stored. The screen works them out from the
order this service returns, so dragging never changes a shot's id.

Every method takes ids the caller has already checked: the plan comes from a
route that checked the person owns it, or from a session tool bound to its session.
The approved location, the sun times, and where each shot sits on the shoot day
are not read here: a shot has no scheduled time, because that lives in
`planner.timeline_entry` and `TimelineService` owns it. The session tool that calls
`describe_shot_context` adds the schedule from there, and the location and sun
times from the plan. How long a shot takes is never stored here: the shot's
block on the shoot day holds its start and end, and the person stretches it on
the timeline. A new shot block is 5 minutes long.

A setup that is on the shoot day is exactly the span of its shots' blocks, so
the stored functions that change the shot list keep the blocks in step, inside
the database. Removing a shot (`set_shot_status` with `removed`) removes its
blocks on the shoot day, so a shot that is off the list never keeps a time and
its setup block shrinks. Adding, duplicating, accepting, or moving a shot into
a setup that is on the shoot day gives the shot a 5-minute block at the end of
that setup block (`planner.sync_setup_blocks_with_shots`). Deleting a setup
removes its blocks and its shots' blocks.
"""

from uuid import UUID

from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from backend.bin.db_service import DbService
from backend.plan.context_text import (
    NONE_YET_PLACEHOLDER,
    NOTHING_YET_PLACEHOLDER,
    join_bullet_lines,
)
from backend.plan.plan_gear_service import PlanGearService
from backend.plan.plan_reference_image import shrink_to_longest_side_jpeg
from backend.schemas.partial_update import merge_sent_fields
from backend.schemas.shot_models import (
    ArrangedShot,
    LocationGroupArrangement,
    NewShot,
    NewShotLocation,
    NewShotSetup,
    Shot,
    ShotArrangement,
    ShotCaptureStatus,
    ShotGroupArrangement,
    ShotList,
    ShotLocation,
    ShotLocationUpdate,
    ShotReferenceImage,
    ShotSetup,
    ShotSetupUpdate,
    ShotStatus,
    ShotSuggestion,
    ShotType,
    ShotUpdate,
)
from backend.schemas.text_comparison import find_item_with_same_name

# The sentence the screen shows when a drag was made from an out-of-date list.
STALE_SHOT_LIST_MESSAGE = "The shot list changed. Reload it, then move the shot again."


class ShotNotFound(Exception):
    """Raised when a shot id is not a shot of the plan in the URL."""


class ShotSetupNotFound(Exception):
    """Raised when a setup id is not a setup of the plan in the URL."""


class ShotLocationNotFound(Exception):
    """Raised when a location id is not a location of the plan in the URL."""


class ShotRejected(Exception):
    """Raised when a shot or setup cannot be saved the way the request asked.

    The route returns this as HTTP 409. Today it means one of three things: the
    shot names a kit item or a setup that is not on the plan, a setup names a
    location that is not on the plan, or a drag names a shot, setup, or location
    that is not on the list.

    Attributes:
        detail: Why the request was refused, written for the screen.
    """

    def __init__(self, detail: str) -> None:
        """Keep the reason the screen shows.

        Args:
            detail: Why the request was refused.
        """
        self.detail = detail
        super().__init__(detail)


class ShotSuggestionOutcome(BaseModel):
    """What `suggest_shots` stored, and what it left out.

    Attributes:
        stored_shots: The rows stored with status `suggested`, in order.
        skipped_reasons: One sentence for each suggestion that was not stored,
            which Claude reads so it does not repeat the mistake.
        unmatched_gear_notes: One sentence for each kit item named by a stored
            shot that is not on the plan, so the shot was stored without it.
        created_group_notes: One sentence for each setup or location that the
            suggestions added to the shot list, so Claude can tell the person.
    """

    stored_shots: list[Shot] = Field(default_factory=list)
    skipped_reasons: list[str] = Field(default_factory=list)
    unmatched_gear_notes: list[str] = Field(default_factory=list)
    created_group_notes: list[str] = Field(default_factory=list)


def _remove_repeated_ids_keeping_order(*, ids: list[UUID]) -> list[UUID]:
    """Drop an id that appears twice, keeping the first place of each id.

    A shot lists each kit item once. A request that names the same item twice
    (two tabs, or Claude repeating a name) would otherwise store it twice and
    the card would print the item's name twice.

    Args:
        ids: The ids in the order the caller gave them.

    Returns:
        The same ids with each one once, in the order they first appeared.
    """
    ids_without_repeats: list[UUID] = []
    for id_to_keep in ids:
        if id_to_keep not in ids_without_repeats:
            ids_without_repeats.append(id_to_keep)
    return ids_without_repeats


def _describe_locations(*, locations: list[ShotLocation]) -> str:
    """List the plan's locations as the lines Claude reads, or say there are none.

    Args:
        locations: The plan's locations, in list order.

    Returns:
        One `- name` line for each location, or `- none yet`.
    """
    location_lines = [f"- {location.location_name}" for location in locations]
    return join_bullet_lines(
        bullet_lines=location_lines, empty_placeholder=NONE_YET_PLACEHOLDER
    )


def _describe_setups(*, locations: list[ShotLocation], setups: list[ShotSetup]) -> str:
    """List the plan's setups as the lines Claude reads, each with its location's name.

    Claude only sees names, never ids, so a setup under a location reads
    `- Backlit sunset at Rooftop`. The locations and the setups are read by
    two separate calls, so a location added between them may be missing from
    `locations`. That setup is listed without its location instead of failing
    the whole description.

    Args:
        locations: The plan's locations, which hold the names.
        setups: The plan's setups, in display order.

    Returns:
        One line for each setup, or `- none yet`.
    """
    location_name_by_shot_location_id = {
        location.shot_location_id: location.location_name for location in locations
    }
    setup_lines: list[str] = []
    for setup in setups:
        location_text = ""
        location_name = location_name_by_shot_location_id.get(setup.shot_location_id)
        if location_name is not None:
            location_text = f" at {location_name}"
        setup_lines.append(f"- {setup.setup_name}{location_text}")
    return join_bullet_lines(
        bullet_lines=setup_lines, empty_placeholder=NONE_YET_PLACEHOLDER
    )


def _require_arrangement_matches_list(
    *,
    shot_arrangement: ShotArrangement,
    current_location_ids: set[UUID],
    current_setup_ids: set[UUID],
    shown_shot_ids: set[UUID],
) -> None:
    """Refuse a drag that was made from an out-of-date list.

    The screen sends the order of every location, the setups under each, and
    every shot it shows. A missing, repeated, or unknown id means the screen is
    working from an old list (Claude added a shot, or another tab deleted a
    setup or a location), so the request is refused and the screen loads the
    list again instead of saving a wrong order. The rules are:

    1. The location groups name exactly the plan's locations, each once, plus
       at most one group with no location.
    2. The setup ids across all location groups are exactly the plan's setups,
       each once.
    3. Each shot group names no setup, or a setup of the plan, and no setup has
       two groups.
    4. The shot ids across all shot groups are exactly the shots on the list,
       each once.

    Args:
        shot_arrangement: The order the screen sent.
        current_location_ids: The ids of the plan's locations as stored now.
        current_setup_ids: The ids of the plan's setups as stored now.
        shown_shot_ids: The ids of the suggested and accepted shots as stored now.

    Raises:
        ShotRejected: The arrangement does not match the stored list.
    """
    group_location_ids = [
        group.shot_location_id for group in shot_arrangement.location_groups
    ]
    groups_are_unique = len(group_location_ids) == len(set(group_location_ids))
    sent_location_ids = {
        group_location_id
        for group_location_id in group_location_ids
        if group_location_id is not None
    }
    locations_match = groups_are_unique and sent_location_ids == current_location_ids

    sent_setup_ids: list[UUID] = []
    for location_group in shot_arrangement.location_groups:
        sent_setup_ids.extend(location_group.setup_ids)
    setups_match = (
        len(sent_setup_ids) == len(set(sent_setup_ids))
        and set(sent_setup_ids) == current_setup_ids
    )

    group_setup_ids = [group.shot_setup_id for group in shot_arrangement.shot_groups]
    shot_groups_are_unique = len(group_setup_ids) == len(set(group_setup_ids))
    groups_name_known_setups = all(
        group_setup_id is None or group_setup_id in current_setup_ids
        for group_setup_id in group_setup_ids
    )
    sent_shot_ids: list[UUID] = []
    for group in shot_arrangement.shot_groups:
        sent_shot_ids.extend(group.shot_ids)
    shots_match = (
        len(sent_shot_ids) == len(set(sent_shot_ids))
        and set(sent_shot_ids) == shown_shot_ids
    )
    if not (
        locations_match
        and setups_match
        and shot_groups_are_unique
        and groups_name_known_setups
        and shots_match
    ):
        raise ShotRejected(detail=STALE_SHOT_LIST_MESSAGE)


def _build_location_layout_json(
    *, location_groups: list[LocationGroupArrangement]
) -> list[dict[str, object]]:
    """Turn the location groups of a drag into the JSON `planner.arrange_shots` reads.

    The stored function takes plain JSON, so ids become text and a missing
    location stays null.

    Args:
        location_groups: The groups the screen sent, in screen order.

    Returns:
        One dict per group, with `shot_location_id` and `setup_ids`.
    """
    location_layout: list[dict[str, object]] = []
    for group in location_groups:
        group_location_text = (
            None if group.shot_location_id is None else str(group.shot_location_id)
        )
        location_layout.append(
            {
                "shot_location_id": group_location_text,
                "setup_ids": [str(setup_id) for setup_id in group.setup_ids],
            }
        )
    return location_layout


def _build_shot_layout_json(
    *, shot_groups: list[ShotGroupArrangement]
) -> list[dict[str, object]]:
    """Turn the groups of a drag into the JSON `planner.arrange_shots` reads.

    The stored function takes plain JSON, so ids become text and a missing
    setup stays null.

    Args:
        shot_groups: The groups the screen sent, in screen order.

    Returns:
        One dict per group, with `shot_setup_id` and `shot_ids`.
    """
    shot_layout: list[dict[str, object]] = []
    for group in shot_groups:
        group_setup_text = (
            None if group.shot_setup_id is None else str(group.shot_setup_id)
        )
        shot_layout.append(
            {
                "shot_setup_id": group_setup_text,
                "shot_ids": [str(shot_id) for shot_id in group.shot_ids],
            }
        )
    return shot_layout


class ShotService:
    """Read and change the shot list of a plan, and store Claude's suggestions for it.

    The class is built once in `main.py` with the database connection and the
    plan gear service. The gear service is a collaborator because a shot may
    name kit items, and each item must be on the same plan. The tests replace
    both with fakes.
    """

    def __init__(
        self,
        *,
        db_service: DbService,
        plan_gear_service: PlanGearService,
    ) -> None:
        """Keep the services the methods call.

        Args:
            db_service: Runs the `planner.*_shot*` stored functions.
            plan_gear_service: Reads the plan's kit list.
        """
        self._db_service = db_service
        self._plan_gear_service = plan_gear_service

    def list_shot_list(self, *, plan_id: UUID) -> ShotList:
        """Return what the Shots tab shows: the plan's locations, setups, and shots in display order.

        Args:
            plan_id: The plan whose shot list is read.

        Returns:
            The locations, the setups location by location, and every suggested
            or accepted shot ordered setup by setup with the unassigned shots
            last.
        """
        return ShotList(
            locations=self._list_locations(plan_id=plan_id),
            setups=self.list_setups(plan_id=plan_id),
            shots=self.list_shots(plan_id=plan_id),
        )

    def list_shots(self, *, plan_id: UUID) -> list[Shot]:
        """Return the rows the Shots tab shows: every shot except the removed ones.

        A removed row stays stored so Claude does not suggest the same shot
        again, but the person dropped it, so the screen does not draw it.

        Args:
            plan_id: The plan whose shot list is read.

        Returns:
            The suggested and accepted shots, in display order.
        """
        every_shot = self._list_every_shot(plan_id=plan_id)
        return [shot for shot in every_shot if shot.shot_status != "removed"]

    def add_shot(self, *, plan_id: UUID, new_shot: NewShot) -> Shot:
        """Put a shot the person wrote on the list, at the end of its setup, already accepted.

        A shot the person adds again after removing it is stored as a new row.
        The list position is the next free number in the shot's setup, so it
        never lands between shots the person already ordered.

        Args:
            plan_id: The plan the shot is added to.
            new_shot: The shot the person wrote.

        Returns:
            The stored row, with status `accepted`.

        Raises:
            ShotRejected: The shot names a kit item or a setup that is not on
                the plan.
        """
        plan_gear_ids = _remove_repeated_ids_keeping_order(ids=new_shot.plan_gear_ids)
        self._require_kit_items_on_plan(plan_id=plan_id, plan_gear_ids=plan_gear_ids)
        self._require_setup_on_plan(
            plan_id=plan_id, shot_setup_id=new_shot.shot_setup_id
        )
        return self._insert_shot_row(
            plan_id=plan_id,
            shot_setup_id=new_shot.shot_setup_id,
            title=new_shot.title,
            description=new_shot.description,
            shot_type=new_shot.shot_type,
            pose=new_shot.pose,
            lighting=new_shot.lighting,
            plan_gear_ids=plan_gear_ids,
            shot_status="accepted",
        )

    def update_shot(
        self, *, plan_id: UUID, shot_id: UUID, shot_update: ShotUpdate
    ) -> Shot:
        """Change the fields the person edited and keep every other field as stored.

        The stored function writes every editable field, so the service reads
        the stored row first and merges. A field that was not sent keeps its
        value, and a field sent as null is cleared: `model_fields_set` tells
        the two apart. The title cannot be cleared. Editing a shot's text never
        moves or resizes its blocks on the shoot day. Moving the shot to
        another setup does change the schedule: when that setup is on the shoot
        day, the stored function moves the shot's block to the end of the
        setup's block, or adds one there, and the setup block grows to cover
        it.

        Args:
            plan_id: The plan the shot belongs to.
            shot_id: The shot to change.
            shot_update: The edit, with only the changed fields set.

        Returns:
            The row after the change.

        Raises:
            ShotNotFound: The plan has no shot with this id.
            ShotRejected: The shot names a kit item or a setup that is not on
                the plan, or the edit tries to clear the title.
        """
        stored_shot = self._find_shot(plan_id=plan_id, shot_id=shot_id)
        sent_fields = shot_update.model_fields_set
        if "title" in sent_fields and shot_update.title is None:
            raise ShotRejected(detail="A shot needs a title.")
        merged_shot = merge_sent_fields(stored_row=stored_shot, partial_update=shot_update)
        merged_plan_gear_ids = _remove_repeated_ids_keeping_order(
            ids=merged_shot.plan_gear_ids
        )
        newly_planned_gear_ids = [
            plan_gear_id
            for plan_gear_id in merged_plan_gear_ids
            if plan_gear_id not in stored_shot.plan_gear_ids
        ]
        self._require_kit_items_on_plan(
            plan_id=plan_id, plan_gear_ids=newly_planned_gear_ids
        )
        if merged_shot.shot_setup_id != stored_shot.shot_setup_id:
            self._require_setup_on_plan(
                plan_id=plan_id, shot_setup_id=merged_shot.shot_setup_id
            )
        changed_shot = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_shot",
            parameters={
                "_plan_id": plan_id,
                "_shot_id": shot_id,
                "_shot_setup_id": merged_shot.shot_setup_id,
                "_title": merged_shot.title,
                "_description": merged_shot.description,
                "_shot_type": merged_shot.shot_type,
                "_pose": merged_shot.pose,
                "_lighting": merged_shot.lighting,
                "_plan_gear_ids": merged_plan_gear_ids,
            },
            row_model=Shot,
        )
        if changed_shot is None:
            raise ShotNotFound
        return changed_shot

    def set_shot_status(
        self, *, plan_id: UUID, shot_id: UUID, shot_status: ShotStatus
    ) -> Shot:
        """Accept a suggestion, dismiss it, or remove a shot from the list.

        Removing a shot also removes its blocks from the shoot-day schedule (the
        stored function does both in one call), so a shot that is off the list
        never keeps a time. The block rows stay stored with status `removed`.

        Args:
            plan_id: The plan the shot belongs to. A shot of another plan is
                reported as missing.
            shot_id: The shot to change.
            shot_status: The status to set.

        Returns:
            The row after the change.

        Raises:
            ShotNotFound: The plan has no shot with this id.
        """
        changed_shot = self._db_service.call_sp_one_or_none(
            sp_name="planner.set_shot_status",
            parameters={
                "_plan_id": plan_id,
                "_shot_id": shot_id,
                "_shot_status": shot_status,
            },
            row_model=Shot,
        )
        if changed_shot is None:
            raise ShotNotFound
        return changed_shot

    def duplicate_shot(self, *, plan_id: UUID, shot_id: UUID) -> Shot:
        """Copy an accepted shot to the place right below it in the same setup.

        The person picks Duplicate in a shot's menu to plan a variation of a
        shot without typing it again. The copy keeps every creative field and
        its own copy of the reference picture, and starts at `planned` because
        it has not been taken yet. The original's block on the shoot day stays
        with the original, but when the setup is on the shoot day the copy
        gets a 5-minute block at the end of the setup block. The stored
        function moves the later shots of the setup down one place and
        inserts the copy in one call, so the list is never left with two
        shots in one place.

        Args:
            plan_id: The plan the shot belongs to. A shot of another plan is
                reported as missing.
            shot_id: The shot to copy.

        Returns:
            The new row, with status `accepted`.

        Raises:
            ShotNotFound: The plan has no accepted shot with this id. A
                suggestion is answered with Accept, not copied.
        """
        copied_shot = self._db_service.call_sp_one_or_none(
            sp_name="planner.duplicate_shot",
            parameters={"_plan_id": plan_id, "_shot_id": shot_id},
            row_model=Shot,
        )
        if copied_shot is None:
            raise ShotNotFound
        return copied_shot

    def set_capture_status(
        self, *, plan_id: UUID, shot_id: UUID, capture_status: ShotCaptureStatus
    ) -> Shot:
        """Record how far a shot has got on the shoot day: planned, captured, or skipped.

        Args:
            plan_id: The plan the shot belongs to.
            shot_id: The shot to change.
            capture_status: The capture status to set.

        Returns:
            The row after the change.

        Raises:
            ShotNotFound: The plan has no shot with this id.
        """
        changed_shot = self._db_service.call_sp_one_or_none(
            sp_name="planner.set_shot_capture_status",
            parameters={
                "_plan_id": plan_id,
                "_shot_id": shot_id,
                "_capture_status": capture_status,
            },
            row_model=Shot,
        )
        if changed_shot is None:
            raise ShotNotFound
        return changed_shot

    def add_shot_location(
        self, *, plan_id: UUID, new_shot_location: NewShotLocation
    ) -> ShotLocation:
        """Add a location at the end of the plan's locations.

        The location starts with no setup: the person lists the places first
        and plans what to shoot at each one afterwards.

        Args:
            plan_id: The plan the location is added to.
            new_shot_location: The name of the place.

        Returns:
            The stored location.
        """
        return self._db_service.call_sp_one(
            sp_name="planner.insert_shot_location",
            parameters={
                "_plan_id": plan_id,
                "_location_name": new_shot_location.location_name,
            },
            row_model=ShotLocation,
        )

    def update_shot_location(
        self,
        *,
        plan_id: UUID,
        shot_location_id: UUID,
        shot_location_update: ShotLocationUpdate,
    ) -> ShotLocation:
        """Rename a location. Its setups stay under it.

        Args:
            plan_id: The plan the location belongs to. A location of another
                plan is reported as missing.
            shot_location_id: The location to rename.
            shot_location_update: The new name.

        Returns:
            The location after the change.

        Raises:
            ShotLocationNotFound: The plan has no location with this id.
        """
        changed_location = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_shot_location",
            parameters={
                "_plan_id": plan_id,
                "_shot_location_id": shot_location_id,
                "_location_name": shot_location_update.location_name,
            },
            row_model=ShotLocation,
        )
        if changed_location is None:
            raise ShotLocationNotFound
        return changed_location

    def delete_shot_location(self, *, plan_id: UUID, shot_location_id: UUID) -> None:
        """Delete a location and keep its setups on the list, with no location.

        The person deleted the place, not the arrangements and shots they
        planned, so the stored function moves the setups out of the location
        instead of deleting them. Their shots stay in them.

        Args:
            plan_id: The plan the location belongs to. A location of another
                plan is reported as missing.
            shot_location_id: The location to delete.

        Raises:
            ShotLocationNotFound: The plan has no location with this id.
        """
        deleted_location = self._db_service.call_sp_one_or_none(
            sp_name="planner.delete_shot_location",
            parameters={"_plan_id": plan_id, "_shot_location_id": shot_location_id},
            row_model=ShotLocation,
        )
        if deleted_location is None:
            raise ShotLocationNotFound

    def add_shot_setup(
        self, *, plan_id: UUID, new_shot_setup: NewShotSetup
    ) -> ShotSetup:
        """Add a setup at the end of the plan's setups, under its location if it has one.

        Args:
            plan_id: The plan the setup is added to.
            new_shot_setup: The name, and the location if the person picked one.

        Returns:
            The stored setup.

        Raises:
            ShotRejected: The setup names a location that is not on the plan.
        """
        self._require_location_on_plan(
            plan_id=plan_id, shot_location_id=new_shot_setup.shot_location_id
        )
        return self._db_service.call_sp_one(
            sp_name="planner.insert_shot_setup",
            parameters={
                "_plan_id": plan_id,
                "_setup_name": new_shot_setup.setup_name,
                "_shot_location_id": new_shot_setup.shot_location_id,
            },
            row_model=ShotSetup,
        )

    def update_shot_setup(
        self, *, plan_id: UUID, shot_setup_id: UUID, shot_setup_update: ShotSetupUpdate
    ) -> ShotSetup:
        """Change the name or the location of a setup and keep the field that was not sent.

        The stored function writes both fields, so the service reads the
        stored setup first and merges, as `update_shot` does.

        Args:
            plan_id: The plan the setup belongs to.
            shot_setup_id: The setup to change.
            shot_setup_update: The edit, with only the changed fields set.

        Returns:
            The setup after the change.

        Raises:
            ShotSetupNotFound: The plan has no setup with this id.
            ShotRejected: The edit tries to clear the name, or names a location
                that is not on the plan.
        """
        stored_setup = self._find_setup(plan_id=plan_id, shot_setup_id=shot_setup_id)
        sent_fields = shot_setup_update.model_fields_set
        if "setup_name" in sent_fields and shot_setup_update.setup_name is None:
            raise ShotRejected(detail="A setup needs a name.")
        merged_setup = merge_sent_fields(
            stored_row=stored_setup, partial_update=shot_setup_update
        )
        if merged_setup.shot_location_id != stored_setup.shot_location_id:
            self._require_location_on_plan(
                plan_id=plan_id, shot_location_id=merged_setup.shot_location_id
            )
        changed_setup = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_shot_setup",
            parameters={
                "_plan_id": plan_id,
                "_shot_setup_id": shot_setup_id,
                "_setup_name": merged_setup.setup_name,
                "_shot_location_id": merged_setup.shot_location_id,
            },
            row_model=ShotSetup,
        )
        if changed_setup is None:
            raise ShotSetupNotFound
        return changed_setup

    def duplicate_shot_setup(self, *, plan_id: UUID, shot_setup_id: UUID) -> ShotSetup:
        """Copy a setup and its accepted shots to the place right below it, under the same location.

        The person picks Duplicate in a setup's menu to plan a variation of a
        whole arrangement, such as the same shots in different light, without
        typing every shot again. The copy has the same name, and each of its
        shots is a copy made the way `duplicate_shot` makes one. Suggestions
        and the original's blocks on the shoot day stay with the original. The
        stored function copies the setup and its shots in one call, so a
        failure never leaves a setup with only some of its shots.

        Args:
            plan_id: The plan the setup belongs to. A setup of another plan is
                reported as missing.
            shot_setup_id: The setup to copy.

        Returns:
            The new setup row.

        Raises:
            ShotSetupNotFound: The plan has no setup with this id.
        """
        copied_setup = self._db_service.call_sp_one_or_none(
            sp_name="planner.duplicate_shot_setup",
            parameters={"_plan_id": plan_id, "_shot_setup_id": shot_setup_id},
            row_model=ShotSetup,
        )
        if copied_setup is None:
            raise ShotSetupNotFound
        return copied_setup

    def delete_shot_setup(self, *, plan_id: UUID, shot_setup_id: UUID) -> None:
        """Delete a setup and keep its shots on the list as unassigned shots.

        The person deleted the arrangement, not the pictures they planned, so
        the stored function moves the shots out of the setup instead of
        deleting them.

        Args:
            plan_id: The plan the setup belongs to. A setup of another plan is
                reported as missing.
            shot_setup_id: The setup to delete.

        Raises:
            ShotSetupNotFound: The plan has no setup with this id.
        """
        deleted_setup = self._db_service.call_sp_one_or_none(
            sp_name="planner.delete_shot_setup",
            parameters={"_plan_id": plan_id, "_shot_setup_id": shot_setup_id},
            row_model=ShotSetup,
        )
        if deleted_setup is None:
            raise ShotSetupNotFound

    def arrange_shots(
        self, *, plan_id: UUID, shot_arrangement: ShotArrangement
    ) -> ShotList:
        """Save a drag: the order of the locations, the location and order of each setup, and the setup of each shot.

        The arrangement must name every location, every setup, and every shown
        shot exactly once (see `_require_arrangement_matches_list`). The stored
        function saves the locations, the setups, and the shots in one
        statement, so the list is never left half-moved. The numbers and
        letters on the screen follow from the saved order, so nothing is
        returned that the screen has to renumber.

        Args:
            plan_id: The plan whose list is rearranged.
            shot_arrangement: The new order of the locations, the setups under
                each location, and the shots in each setup.

        Returns:
            The locations, setups, and shots in the new order.

        Raises:
            ShotRejected: The arrangement is not exactly the stored list.
        """
        current_location_ids = {
            location.shot_location_id
            for location in self._list_locations(plan_id=plan_id)
        }
        current_setup_ids = {
            setup.shot_setup_id for setup in self.list_setups(plan_id=plan_id)
        }
        shown_shot_ids = {shot.shot_id for shot in self.list_shots(plan_id=plan_id)}
        _require_arrangement_matches_list(
            shot_arrangement=shot_arrangement,
            current_location_ids=current_location_ids,
            current_setup_ids=current_setup_ids,
            shown_shot_ids=shown_shot_ids,
        )
        location_layout = _build_location_layout_json(
            location_groups=shot_arrangement.location_groups
        )
        shot_layout = _build_shot_layout_json(shot_groups=shot_arrangement.shot_groups)
        self._db_service.call_sp_many(
            sp_name="planner.arrange_shots",
            parameters={
                "_plan_id": plan_id,
                "_location_layout": Jsonb(obj=location_layout),
                "_shot_layout": Jsonb(obj=shot_layout),
            },
            row_model=ArrangedShot,
        )
        return self.list_shot_list(plan_id=plan_id)

    def set_reference_image(
        self, *, plan_id: UUID, shot_id: UUID, uploaded_image_bytes: bytes
    ) -> Shot:
        """Shrink an uploaded picture and store it as the shot's reference image.

        The picture is shrunk before it is stored, so
        `planner.shot_reference_image` only ever holds a JPEG whose longer side
        is at most 2048 pixels, never the original file of several megabytes.
        A shot has one picture, so a second upload replaces the first.

        Args:
            plan_id: The plan the shot belongs to. A shot of another plan is
                reported as missing.
            shot_id: The shot the picture is for.
            uploaded_image_bytes: The file the browser uploaded.

        Returns:
            The shot, with the new `reference_image_url` and no image bytes.

        Raises:
            UnreadableImage: The file is not an image Pillow can open.
            ShotNotFound: The plan has no shot with this id.
        """
        shrunk_jpeg_bytes = shrink_to_longest_side_jpeg(
            uploaded_image_bytes=uploaded_image_bytes
        )
        changed_shot = self._db_service.call_sp_one_or_none(
            sp_name="planner.upsert_shot_reference_image",
            parameters={
                "_plan_id": plan_id,
                "_shot_id": shot_id,
                "_image_bytes": shrunk_jpeg_bytes,
            },
            row_model=Shot,
        )
        if changed_shot is None:
            raise ShotNotFound
        return changed_shot

    def remove_reference_image(self, *, plan_id: UUID, shot_id: UUID) -> Shot:
        """Delete the shot's reference picture so the card shows the placeholder again.

        A shot with no picture is returned unchanged, so repeating the call is
        safe.

        Args:
            plan_id: The plan the shot belongs to.
            shot_id: The shot whose picture is removed.

        Returns:
            The shot, with no `reference_image_url`.

        Raises:
            ShotNotFound: The plan has no shot with this id.
        """
        changed_shot = self._db_service.call_sp_one_or_none(
            sp_name="planner.delete_shot_reference_image",
            parameters={"_plan_id": plan_id, "_shot_id": shot_id},
            row_model=Shot,
        )
        if changed_shot is None:
            raise ShotNotFound
        return changed_shot

    def get_reference_image(
        self, *, plan_id: UUID, shot_id: UUID
    ) -> ShotReferenceImage:
        """Return the stored picture of a shot.

        This is the only method that reads the image bytes, and only the image
        route calls it, so listing the shots never carries pictures.

        Args:
            plan_id: The plan the shot belongs to.
            shot_id: The shot whose picture the browser asked for.

        Returns:
            The picture.

        Raises:
            ShotNotFound: The plan has no such shot, or the shot has no picture.
        """
        reference_image = self._db_service.call_sp_one_or_none(
            sp_name="planner.get_shot_reference_image",
            parameters={"_plan_id": plan_id, "_shot_id": shot_id},
            row_model=ShotReferenceImage,
        )
        if reference_image is None:
            raise ShotNotFound
        return reference_image

    def suggest_shots(
        self, *, plan_id: UUID, suggestions: list[ShotSuggestion]
    ) -> ShotSuggestionOutcome:
        """Store the shots Claude suggests as unassigned rows with status `suggested`.

        Nothing is on the shot list until the person presses Accept. A
        suggestion is skipped, with a reason Claude reads, when the plan
        already has a shot with the same title (so Claude cannot make a second
        row) or the person removed such a shot (so Claude does not offer it
        again). A suggestion may name a kit item that is accepted or still
        suggested, so a shot Claude suggests right after `suggest_plan_gear`,
        in the same reply, keeps the item it needs. A suggestion that names a
        kit item the plan does not have, or one the person dismissed or
        removed, is still stored without that item, and a note tells Claude.

        A suggestion that names a setup is stored in it
        (`_find_or_add_setup_named_by`), and the setup is added, under its
        location, when the plan has none of that name. Without this, a plan
        built by Claude would be a flat list of shots that belong to no setup
        and no location, and the Shoot Day schedule, which times whole setups,
        would have nothing to place. The setup and location rows are added at
        once, because they are only containers, while each shot waits for the
        person to accept it. A suggestion has no time, because the person
        places setups on the Shoot Day chart.

        Args:
            plan_id: The plan the suggestions are for.
            suggestions: The shots Claude passed to the tool.

        Returns:
            The stored rows, the reasons for skipped shots, the notes about
            kit items that were not found, and the notes about setups and
            locations that were added.
        """
        every_shot = self._list_every_shot(plan_id=plan_id)
        kit_items = self._plan_gear_service.list_plan_gear(plan_id=plan_id)
        locations = self._list_locations(plan_id=plan_id)
        setups = self.list_setups(plan_id=plan_id)
        outcome = ShotSuggestionOutcome()
        for suggestion in suggestions:
            shot_with_same_title = find_item_with_same_name(
                items=every_shot, name=suggestion.title, read_name=lambda shot: shot.title
            )
            if shot_with_same_title is not None:
                if shot_with_same_title.shot_status == "removed":
                    outcome.skipped_reasons.append(
                        f"{suggestion.title} was removed by the person, so it is not "
                        "suggested again."
                    )
                else:
                    outcome.skipped_reasons.append(
                        f"{suggestion.title} is already on the list."
                    )
                continue
            planned_gear_ids: list[UUID] = []
            for gear_display_name in suggestion.gear_display_names:
                planned_kit_item = find_item_with_same_name(
                    items=kit_items,
                    name=gear_display_name,
                    read_name=lambda kit_item: kit_item.display_name,
                )
                if planned_kit_item is None:
                    outcome.unmatched_gear_notes.append(
                        f"{gear_display_name} is not on the plan's kit list, so "
                        f"{suggestion.title} was stored without it. Name only kit "
                        "items get_shot_context lists, or suggest the item with "
                        "suggest_plan_gear before suggest_shots."
                    )
                    continue
                planned_gear_ids.append(planned_kit_item.plan_gear_id)
            shot_setup_id = self._find_or_add_setup_named_by(
                plan_id=plan_id,
                suggestion=suggestion,
                locations=locations,
                setups=setups,
                outcome=outcome,
            )
            stored_shot = self._insert_shot_row(
                plan_id=plan_id,
                shot_setup_id=shot_setup_id,
                title=suggestion.title,
                description=suggestion.description,
                shot_type=suggestion.shot_type,
                pose=suggestion.pose,
                lighting=suggestion.lighting,
                plan_gear_ids=_remove_repeated_ids_keeping_order(ids=planned_gear_ids),
                shot_status="suggested",
            )
            every_shot.append(stored_shot)
            outcome.stored_shots.append(stored_shot)
        return outcome

    def _find_or_add_setup_named_by(
        self,
        *,
        plan_id: UUID,
        suggestion: ShotSuggestion,
        locations: list[ShotLocation],
        setups: list[ShotSetup],
        outcome: ShotSuggestionOutcome,
    ) -> UUID | None:
        """Return the setup a suggestion names, adding the setup and its location when the plan has none of that name.

        A setup that already exists is used as it is, with the location it is
        under, because Claude must not move a setup the person arranged. A new
        setup goes under the location the suggestion names, which is added when
        it is new as well. A suggestion with no setup name stays ungrouped. The
        `locations` and `setups` lists are the caller's copies of the plan's
        rows and are extended here, so the next suggestion of the same call
        finds the rows added by this one, and no setup is added twice.

        Args:
            plan_id: The plan the suggestion is for.
            suggestion: The suggestion, which may name a setup and a location.
            locations: The plan's locations. New ones are appended.
            setups: The plan's setups. A new one is appended.
            outcome: Collects a note for each setup or location added.

        Returns:
            The setup's id, or None when the suggestion names no setup.
        """
        if suggestion.shot_setup_name is None:
            return None
        existing_setup = find_item_with_same_name(
            items=setups,
            name=suggestion.shot_setup_name,
            read_name=lambda setup: setup.setup_name,
        )
        if existing_setup is not None:
            return existing_setup.shot_setup_id
        shot_location_id: UUID | None = None
        if suggestion.shot_location_name is not None:
            location = find_item_with_same_name(
                items=locations,
                name=suggestion.shot_location_name,
                read_name=lambda location: location.location_name,
            )
            if location is None:
                location = self.add_shot_location(
                    plan_id=plan_id,
                    new_shot_location=NewShotLocation(
                        location_name=suggestion.shot_location_name
                    ),
                )
                locations.append(location)
                outcome.created_group_notes.append(
                    f"Added the location {location.location_name}."
                )
            shot_location_id = location.shot_location_id
        added_setup = self.add_shot_setup(
            plan_id=plan_id,
            new_shot_setup=NewShotSetup(
                setup_name=suggestion.shot_setup_name,
                shot_location_id=shot_location_id,
            ),
        )
        setups.append(added_setup)
        outcome.created_group_notes.append(f"Added the setup {added_setup.setup_name}.")
        return added_setup.shot_setup_id

    def describe_shot_context(self, *, plan_id: UUID) -> str:
        """Describe the plan's kit list, locations, setups, and shot list for Claude to read.

        Claude reads this before it suggests shots, so it plans shots around
        the plan's gear, uses the kit names exactly, and does not repeat a shot
        already on the list or one the person removed. The kit holds the
        accepted items and the suggested ones still waiting for the person,
        each with its status, because a shot may use either. Removed items are
        left out, because a shot cannot use them. Ids are left out, because
        Claude never passes an id to a tool. The setups and the shots are
        read by separate calls, so a shot whose setup was added in between is
        listed without its setup name instead of failing the description.

        Args:
            plan_id: The plan whose kit, locations, setups, and shots are described.

        Returns:
            Text with four parts: the accepted and suggested kit items, the
            locations, the setups with their location, and every shot with its
            setup, shot type, pose, lighting, kit items, capture status, and
            review status. Where a shot is on the shoot day is not here; the
            caller adds it from the timeline.
        """
        kit_items = self._plan_gear_service.list_plan_gear(plan_id=plan_id)
        kit_name_by_plan_gear_id = {
            kit_item.plan_gear_id: kit_item.display_name for kit_item in kit_items
        }
        kit_lines = [
            f"- {kit_item.display_name} ({kit_item.gear_type}, {kit_item.gear_source}, "
            f"{kit_item.plan_gear_status})"
            for kit_item in kit_items
        ]
        kit_text = join_bullet_lines(
            bullet_lines=kit_lines, empty_placeholder=NOTHING_YET_PLACEHOLDER
        )

        locations = self._list_locations(plan_id=plan_id)
        setups = self.list_setups(plan_id=plan_id)
        locations_text = _describe_locations(locations=locations)
        setups_text = _describe_setups(locations=locations, setups=setups)
        setup_name_by_shot_setup_id = {
            setup.shot_setup_id: setup.setup_name for setup in setups
        }

        shot_lines: list[str] = []
        for shot in self._list_every_shot(plan_id=plan_id):
            shot_details: list[str] = []
            setup_name = setup_name_by_shot_setup_id.get(shot.shot_setup_id)
            if setup_name is not None:
                shot_details.append(f"setup {setup_name}")
            if shot.shot_type is not None:
                shot_details.append(shot.shot_type)
            if shot.pose is not None:
                shot_details.append(f"pose: {shot.pose}")
            if shot.lighting is not None:
                shot_details.append(f"lighting: {shot.lighting}")
            planned_kit_item_names = [
                kit_name_by_plan_gear_id[plan_gear_id]
                for plan_gear_id in shot.plan_gear_ids
                if plan_gear_id in kit_name_by_plan_gear_id
            ]
            if planned_kit_item_names:
                shot_details.append(f"kit items {', '.join(planned_kit_item_names)}")
            if shot.capture_status != "planned":
                shot_details.append(shot.capture_status)
            shot_details.append(shot.shot_status)
            shot_lines.append(f"- {shot.title} ({', '.join(shot_details)})")
        shots_text = join_bullet_lines(
            bullet_lines=shot_lines, empty_placeholder=NOTHING_YET_PLACEHOLDER
        )
        return (
            "Kit items on this plan (a shot may use an accepted item or a suggested "
            "one the person has not answered yet; a suggested item comes off its "
            f"shots if the person dismisses it):\n{kit_text}\n\n"
            f"Locations on this plan (places the person will shoot at, which setups are grouped under):\n{locations_text}\n\n"
            f"Setups on this plan (an arrangement of light and camera that shots share):\n{setups_text}\n\n"
            "Shots on this plan (a removed shot was dropped by the person, so do not "
            f"suggest it again):\n{shots_text}"
        )

    def _find_shot(self, *, plan_id: UUID, shot_id: UUID) -> Shot:
        """Read the stored row of one shot of the plan, or raise when the plan has none."""
        for shot in self._list_every_shot(plan_id=plan_id):
            if shot.shot_id == shot_id:
                return shot
        raise ShotNotFound

    def _find_setup(self, *, plan_id: UUID, shot_setup_id: UUID) -> ShotSetup:
        """Read the stored row of one setup of the plan, or raise when the plan has none."""
        for setup in self.list_setups(plan_id=plan_id):
            if setup.shot_setup_id == shot_setup_id:
                return setup
        raise ShotSetupNotFound

    def _require_kit_items_on_plan(
        self, *, plan_id: UUID, plan_gear_ids: list[UUID]
    ) -> None:
        """Refuse a kit item that is not an accepted or suggested item of this plan's kit list.

        A foreign key on `planner.shot_plan_gear` checks that the kit row
        exists, but it cannot tell which plan the row belongs to, so the
        service checks. A shot that named another plan's kit would show that
        plan's gear on this plan. A removed row (a suggestion the person
        dismissed, or an item they removed) is refused too, because the person
        said the shoot does not use it. A suggested row is allowed: if the
        person later dismisses it, the database takes it off the shot.

        Args:
            plan_id: The plan the shot is on.
            plan_gear_ids: The kit items the shot names, empty for no item.

        Raises:
            ShotRejected: An item is not a row of this plan, or it is removed.
        """
        if not plan_gear_ids:
            return
        kit_items = self._plan_gear_service.list_plan_gear(plan_id=plan_id)
        kit_gear_ids_on_plan = {kit_item.plan_gear_id for kit_item in kit_items}
        if not set(plan_gear_ids).issubset(kit_gear_ids_on_plan):
            raise ShotRejected(detail="That kit item is not on this plan.")

    def _require_setup_on_plan(
        self, *, plan_id: UUID, shot_setup_id: UUID | None
    ) -> None:
        """Refuse a setup that is not one of this plan's setups.

        A foreign key can check that the setup row exists, but not that it
        belongs to the same plan, so the service checks. A shot that pointed
        at another plan's setup would appear under that plan's heading.

        Args:
            plan_id: The plan the shot is on.
            shot_setup_id: The setup the shot names, or None for no setup.

        Raises:
            ShotRejected: The setup is not a setup of this plan.
        """
        if shot_setup_id is None:
            return
        setups = self.list_setups(plan_id=plan_id)
        if not any(setup.shot_setup_id == shot_setup_id for setup in setups):
            raise ShotRejected(detail="That setup is not on this plan.")

    def _require_location_on_plan(
        self, *, plan_id: UUID, shot_location_id: UUID | None
    ) -> None:
        """Refuse a location that is not one of this plan's locations.

        A foreign key can check that the location row exists, but not that it
        belongs to the same plan, so the service checks. A setup that pointed
        at another plan's location would appear under that plan's heading.

        Args:
            plan_id: The plan the setup is on.
            shot_location_id: The location the setup names, or None for no
                location.

        Raises:
            ShotRejected: The location is not a location of this plan.
        """
        if shot_location_id is None:
            return
        locations = self._list_locations(plan_id=plan_id)
        if not any(
            location.shot_location_id == shot_location_id for location in locations
        ):
            raise ShotRejected(detail="That location is not on this plan.")

    def _list_every_shot(self, *, plan_id: UUID) -> list[Shot]:
        """Read every shot of the plan, removed ones included, by calling `planner.list_shots`."""
        return self._db_service.call_sp_many(
            sp_name="planner.list_shots",
            parameters={"_plan_id": plan_id},
            row_model=Shot,
        )

    def _list_locations(self, *, plan_id: UUID) -> list[ShotLocation]:
        """Read the plan's locations in list order by calling `planner.list_shot_locations`."""
        return self._db_service.call_sp_many(
            sp_name="planner.list_shot_locations",
            parameters={"_plan_id": plan_id},
            row_model=ShotLocation,
        )

    def list_setups(self, *, plan_id: UUID) -> list[ShotSetup]:
        """Read the plan's setups in list order by calling `planner.list_shot_setups`.

        `TimelineService` calls this when it only needs the setups, so it does
        not load every location and shot of the plan through `list_shot_list`.

        Args:
            plan_id: The plan whose setups are read.

        Returns:
            The setups, in the order the Shots tab shows them.
        """
        return self._db_service.call_sp_many(
            sp_name="planner.list_shot_setups",
            parameters={"_plan_id": plan_id},
            row_model=ShotSetup,
        )

    def _insert_shot_row(
        self,
        *,
        plan_id: UUID,
        shot_setup_id: UUID | None,
        title: str,
        description: str | None,
        shot_type: ShotType | None,
        pose: str | None,
        lighting: str | None,
        plan_gear_ids: list[UUID],
        shot_status: ShotStatus,
    ) -> Shot:
        """Store one row at the end of its setup by calling `planner.insert_shot`."""
        return self._db_service.call_sp_one(
            sp_name="planner.insert_shot",
            parameters={
                "_plan_id": plan_id,
                "_shot_setup_id": shot_setup_id,
                "_title": title,
                "_description": description,
                "_shot_type": shot_type,
                "_pose": pose,
                "_lighting": lighting,
                "_plan_gear_ids": plan_gear_ids,
                "_shot_status": shot_status,
            },
            row_model=Shot,
        )
