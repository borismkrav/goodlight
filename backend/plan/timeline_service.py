"""Own a plan's shoot-day schedule: its blocks and Claude's schedule suggestions.

`TimelineService` is the one owner of `planner.timeline_entry`. A block (a
timeline entry) places one thing on the shoot day: a whole shot setup, a single
shot, or a production activity such as arriving or travelling. The row a block
is drawn in on the Shoot Day chart is not stored. It is the location of the
block's setup (`find_location_name_of_block`), so changing a setup's location on
the Shots tab moves its blocks and no second copy of the location can fall out of
step. Scheduled times live only here: the shot list (`ShotService`) holds
creative data and never a start or end time, so a shot stays valid and visible
while it is unscheduled. The service serves two callers:

1. The Shoot Day tab lists the blocks (`list_timeline`), adds a block
   (`add_timeline_entry`), edits one (`update_timeline_entry`), moves or
   resizes several at once (`set_entry_times`), and accepts, dismisses, or
   unschedules one (`set_timeline_entry_status`).
2. The session tools read the schedule and the shot list
   (`describe_timeline_context`, `describe_shot_schedule`) and store Claude's
   suggestions (`suggest_timeline_entries`). A suggestion is a row with status
   `suggested`, so nothing is on the schedule until the person presses Accept.

Times are minutes counted from midnight on the shoot date, in the shoot city, so
a block can run past midnight and the service never converts a time zone. The
one conversion is for Claude, which writes clock times: the plan's confirmed
shoot window decides whether `01:00` means the morning of the shoot date or the
morning after it (`minute_of_shoot_day_for_clock_time`). The service stores the
times it is given. Whether a move should shift later shots is decided by the
screen before it sends the request, and a move in time never changes the shot's
creative setup.

A setup block and its shots' blocks are one unit. Dropping a setup puts a
5-minute block for each accepted shot of the setup on the chart, one after
another, and the setup block is exactly the span of those blocks. When the
person stretches or shortens a shot, the setup block grows or shrinks with it,
and when a shot joins or leaves the setup in the shot list, its block is added
or removed. The stored functions keep this rule (`planner.fit_setup_blocks_to_shot_blocks`
after every time change and `planner.sync_setup_blocks_with_shots` after every
shot list change), so the rule holds however the change was made. How long a
shot takes is decided here only: a shot has no estimate of its own.

Every method takes ids the caller has already checked: the plan comes from a
route that checked the person owns it, or from a session tool bound to its session.
The sun times are not read here: the session tool adds them from the plan.
"""

from typing import NamedTuple
from uuid import UUID

from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from backend.bin.db_service import DbService
from backend.plan.context_text import (
    NONE_YET_PLACEHOLDER,
    NOTHING_YET_PLACEHOLDER,
    join_bullet_lines,
)
from backend.plan.plan_service import PlanService
from backend.plan.shoot_window import (
    ShootWindowTimes,
    find_confirmed_shoot_window,
    format_minute_range_for_claude,
    minute_of_shoot_day_for_clock_time,
)
from backend.plan.shot_service import ShotService
from backend.schemas.partial_update import merge_sent_fields
from backend.schemas.shot_models import Shot, ShotLocation, ShotSetup
from backend.schemas.text_comparison import (
    find_item_with_same_name,
    list_items_with_same_name,
)
from backend.schemas.timeline_models import (
    ACTIVITY_KINDS,
    DEFAULT_BLOCK_MINUTES,
    DEFAULT_SHOT_BLOCK_MINUTES,
    ENDS_AFTER_START_MESSAGE,
    MINUTES_IN_SCHEDULE,
    NewTimelineEntry,
    Timeline,
    TimelineEntry,
    TimelineEntryKind,
    TimelineEntryUpdate,
    TimelineStatus,
    TimelineSuggestion,
    TimelineTimeChanges,
)

# What `find_location_name_of_block` answers for a production activity, and for a
# setup or shot that has no location. The chart shows the same two rows.
PRODUCTION_LOCATION_NAME = "Production"
NO_LOCATION_NAME = "no location"

BLOCK_ENDS_AFTER_SCHEDULE_MESSAGE = (
    "That block would end after the schedule ends, two days after the shoot date starts."
)
SETUP_ENDS_AFTER_SCHEDULE_MESSAGE = (
    "The shots of that setup would end after the schedule ends, two days after the "
    "shoot date starts. Drop the setup earlier."
)
SCHEDULE_MODEL_NOTE = (
    "How the schedule works: a setup block is exactly its shots, each "
    f"{DEFAULT_SHOT_BLOCK_MINUTES} minutes long by default and one after another, so schedule "
    "setups as blocks and give the start; the length of a setup block is worked out "
    "from its shots and the person stretches the shots afterwards. A shot that "
    "belongs to a setup is timed through its setup and is not suggested on its own. "
    "A shot that is in no setup can be suggested as a block of its own."
)
SHOT_BLOCK_OF_SCHEDULED_SETUP_MESSAGE = (
    "This shot is timed through its setup. Take the whole setup off the schedule, "
    "or remove the shot from its setup."
)


class TimelineEntryNotFound(Exception):
    """Raised when a block id is not a block of the plan in the URL."""


class TimelineRejected(Exception):
    """Raised when a block cannot be saved the way the request asked.

    The route returns this as HTTP 409. Today it means the block names a shot or
    setup that is not on the plan, the shot or setup is already on the
    schedule, a block would end before it starts or past the end of the
    schedule, or an edit tries to clear a field that cannot be empty.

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


class SuggestionTarget(NamedTuple):
    """The shot or setup one suggested block names, or why the block is skipped.

    Attributes:
        skipped_reason: The sentence Claude reads when the block is not stored,
            or None when it can be stored.
        shot_id: The shot a shot block times, or None.
        shot_setup_id: The setup a setup block times, or None. A shot block
            never has one here: a shot that belongs to a setup is timed through
            that setup and is skipped.
    """

    skipped_reason: str | None
    shot_id: UUID | None = None
    shot_setup_id: UUID | None = None


class TimelineSuggestionOutcome(BaseModel):
    """What `suggest_timeline_entries` stored, and what it left out.

    Attributes:
        stored_entries: The rows stored with status `suggested`, in order.
        stored_descriptions: One phrase for each stored block, such as
            `Skyline from the pier (17:10-17:30, location Rooftop)`, in the same
            order. A shot or setup block has no title of its own, so the tool
            reads these instead of the rows.
        skipped_reasons: One sentence for each suggestion that was not stored,
            which Claude reads so it does not repeat the mistake.
        overlap_warnings: One sentence for each stored block that overlaps a
            block the person already accepted in the same location, so Claude
            can offer to move it. Overlap in different locations is not
            reported, because parallel work in two locations is normal.
    """

    stored_entries: list[TimelineEntry] = Field(default_factory=list)
    stored_descriptions: list[str] = Field(default_factory=list)
    skipped_reasons: list[str] = Field(default_factory=list)
    overlap_warnings: list[str] = Field(default_factory=list)


def find_location_name_of_block(
    *,
    entry: TimelineEntry,
    shots: list[Shot],
    setups: list[ShotSetup],
    locations: list[ShotLocation],
) -> str:
    """Return the name of the location a block belongs to, which is the row the chart draws it in.

    The Shoot Day chart has one row for each location of the plan, and a block's
    row is not stored: it is worked out from the creative data here, so the
    chart, Claude's text, and the overlap check all agree and a change of a
    setup's location on the Shots tab moves its blocks with no second copy to
    update. The rule:

    - A setup block belongs to the location of its setup.
    - A shot block belongs to the location of the setup its shot is in.
    - A setup or shot with no location, a shot with no setup, and a block whose
      shot or setup is no longer on the shot list belong to `NO_LOCATION_NAME`.
    - An activity (arrive, travel, break, and so on) belongs to
      `PRODUCTION_LOCATION_NAME`, because it is not at one location.

    Two locations may share a name, so callers that compare two blocks by this
    name treat such blocks as being in the same location.

    Args:
        entry: The block to place.
        shots: The plan's shots, to find the setup of a shot block.
        setups: The plan's setups, to find the location of a setup.
        locations: The plan's locations, to read the name.

    Returns:
        The location name, `NO_LOCATION_NAME`, or `PRODUCTION_LOCATION_NAME`.
    """
    if entry.entry_kind in ACTIVITY_KINDS:
        return PRODUCTION_LOCATION_NAME
    shot_setup_id = entry.shot_setup_id
    if entry.entry_kind == "shot":
        block_shot = next(
            (shot for shot in shots if shot.shot_id == entry.shot_id), None
        )
        shot_setup_id = None if block_shot is None else block_shot.shot_setup_id
    block_setup = next(
        (setup for setup in setups if setup.shot_setup_id == shot_setup_id), None
    )
    if block_setup is None or block_setup.shot_location_id is None:
        return NO_LOCATION_NAME
    block_location = next(
        (
            location
            for location in locations
            if location.shot_location_id == block_setup.shot_location_id
        ),
        None,
    )
    if block_location is None:
        return NO_LOCATION_NAME
    return block_location.location_name


def _end_minute_of_setup_block_from_its_shots(
    *,
    start_minute: int,
    shot_setup_id: UUID | None,
    shots: list[Shot],
    suggested_end_minute: int,
) -> int:
    """Return where a suggested setup block ends: the end of its shots, 5 minutes each, one after another.

    A setup block is as long as the shots in it. When the person accepts a
    suggested one, the stored function rebuilds it that way, so a block that
    kept Claude's end (a studio block of three hours around four shots) would
    be shown at one length and then shrink on Accept. Removed shots are not
    counted, because they are not on the shot list. A setup with no shots keeps
    Claude's end, because there is nothing to measure it by.

    Args:
        start_minute: Where the suggested block starts, in minutes of the shoot day.
        shot_setup_id: The setup the block stands for.
        shots: The suggested and accepted shots of the plan.
        suggested_end_minute: The end Claude wrote.

    Returns:
        The end of the block, in minutes of the shoot day.
    """
    shots_in_setup = [
        shot
        for shot in shots
        if shot.shot_setup_id == shot_setup_id and shot.shot_status != "removed"
    ]
    if not shots_in_setup:
        return suggested_end_minute
    return start_minute + DEFAULT_SHOT_BLOCK_MINUTES * len(shots_in_setup)


def _blocks_overlap(*, first_entry: TimelineEntry, second_entry: TimelineEntry) -> bool:
    """Say whether two blocks share any time. A block that starts where another ends does not overlap."""
    return (
        first_entry.start_minute_of_shoot_day < second_entry.end_minute_of_shoot_day
        and second_entry.start_minute_of_shoot_day < first_entry.end_minute_of_shoot_day
    )


def _pick_default_duration_minutes(*, entry_kind: TimelineEntryKind) -> int:
    """Choose how long a new block is when the request did not say.

    A shot block is 5 minutes, because a shot is short and the person stretches
    it on the chart. Every other block (an activity, or a setup with no shots)
    is 30 minutes. A setup that has shots is never sized here: its block is the
    span of its shots' blocks.

    Args:
        entry_kind: What the block is.

    Returns:
        A length in minutes.
    """
    if entry_kind == "shot":
        return DEFAULT_SHOT_BLOCK_MINUTES
    return DEFAULT_BLOCK_MINUTES


def _is_scheduled(*, entry: TimelineEntry) -> bool:
    """Say whether a block is on the schedule or waiting for an answer, which means it is not removed."""
    return entry.timeline_status != "removed"


def _is_accepted_block_of_scheduled_setup(
    *,
    stored_entry: TimelineEntry,
    every_entry: list[TimelineEntry],
    shots: list[Shot],
) -> bool:
    """Say whether a block is an accepted shot block inside a setup block that is on the schedule.

    Such a block cannot be unscheduled alone, because the setup block is
    exactly the span of its shots' blocks. A suggested shot block is not
    counted, so a stale suggestion can still be dismissed.

    Args:
        stored_entry: The block whose status is being changed.
        every_entry: Every stored block of the plan.
        shots: The suggested and accepted shots of the plan.

    Returns:
        True when the block is an accepted shot block and its shot's setup
        has an accepted setup block.
    """
    if (
        stored_entry.entry_kind != "shot"
        or stored_entry.timeline_status != "accepted"
    ):
        return False
    shot = next(
        (shot for shot in shots if shot.shot_id == stored_entry.shot_id), None
    )
    if shot is None or shot.shot_setup_id is None:
        return False
    return any(
        entry.shot_setup_id == shot.shot_setup_id
        and entry.timeline_status == "accepted"
        for entry in every_entry
    )


class TimelineService:
    """Read and change the shoot-day schedule of a plan, and store Claude's suggestions for it.

    The class is built once in `main.py` with the database connection, the shot
    service, and the plan service. The shot service is a collaborator because a
    block may stand for a shot or a setup, and each must be on the same plan, and
    because a setup block is built from the shots of the setup. The plan
    service is a collaborator because the confirmed shoot window decides what a
    clock time from Claude means. The tests replace both with fakes.
    """

    def __init__(
        self,
        *,
        db_service: DbService,
        shot_service: ShotService,
        plan_service: PlanService,
    ) -> None:
        """Keep the services the methods call.

        Args:
            db_service: Runs the `planner.*_timeline_*` stored functions.
            shot_service: Reads the plan's shots and setups.
            plan_service: Loads the plan, whose schedule holds the confirmed
                shoot window.
        """
        self._db_service = db_service
        self._shot_service = shot_service
        self._plan_service = plan_service

    def list_timeline(self, *, plan_id: UUID) -> Timeline:
        """Return what the Shoot Day tab shows: the plan's blocks.

        A removed block stays stored so Claude does not suggest it again, but
        the person unscheduled it, so the screen does not draw it.

        Args:
            plan_id: The plan whose schedule is read.

        Returns:
            The suggested and accepted blocks, earliest first.
        """
        return Timeline(entries=self.list_timeline_entries(plan_id=plan_id))

    def list_timeline_entries(self, *, plan_id: UUID) -> list[TimelineEntry]:
        """Return the blocks the chart shows: every block except the removed ones.

        Args:
            plan_id: The plan whose schedule is read.

        Returns:
            The suggested and accepted blocks, earliest first.
        """
        every_entry = self._list_every_entry(plan_id=plan_id)
        return [entry for entry in every_entry if _is_scheduled(entry=entry)]

    def add_timeline_entry(
        self, *, plan_id: UUID, new_entry: NewTimelineEntry
    ) -> TimelineEntry:
        """Put a block the person placed on the schedule, already accepted.

        The body may leave out the end. It then defaults to 5 minutes for a
        shot block and 30 minutes for an activity. The block's chart row is not
        chosen here: it follows the location of the block's setup.

        A setup block brings its shots with it. The stored function puts a
        5-minute block for each accepted shot of the setup one after another,
        in the order of the shot list, starting at the start of the setup
        block, and the setup block ends where the last of them ends. The end
        in the body is ignored when the setup has shots. A shot of the setup
        that already has a block of its own is moved into its place in the
        sequence instead of getting a second block. A setup with no shots is
        one block as long as the end says, or 30 minutes.

        Args:
            plan_id: The plan the block is added to.
            new_entry: The block the person placed.

        Returns:
            The stored row, with status `accepted`.

        Raises:
            TimelineRejected: The shot or setup is not on the plan, the
                shot or setup is already on the schedule, or the block (or the
                shots of a setup) would end past the end of the schedule.
        """
        shots, setups = self._load_shots_and_setups(plan_id=plan_id)
        every_entry = self._list_every_entry(plan_id=plan_id)
        _require_shot_on_plan_and_not_scheduled(
            shot_id=new_entry.shot_id, shots=shots, every_entry=every_entry
        )
        scheduled_setup = _require_setup_on_plan_and_not_scheduled(
            shot_setup_id=new_entry.shot_setup_id, setups=setups, every_entry=every_entry
        )
        if scheduled_setup is not None:
            accepted_shots_in_setup = [
                shot
                for shot in shots
                if shot.shot_setup_id == scheduled_setup.shot_setup_id
                and shot.shot_status == "accepted"
            ]
            return self._add_setup_block_with_shot_blocks(
                plan_id=plan_id,
                new_entry=new_entry,
                shot_count=len(accepted_shots_in_setup),
            )
        if new_entry.end_minute_of_shoot_day is None:
            end_minute_of_shoot_day = (
                new_entry.start_minute_of_shoot_day
                + _pick_default_duration_minutes(entry_kind=new_entry.entry_kind)
            )
        else:
            end_minute_of_shoot_day = new_entry.end_minute_of_shoot_day
        if end_minute_of_shoot_day > MINUTES_IN_SCHEDULE:
            raise TimelineRejected(detail=BLOCK_ENDS_AFTER_SCHEDULE_MESSAGE)
        return self._insert_entry_row(
            plan_id=plan_id,
            start_minute_of_shoot_day=new_entry.start_minute_of_shoot_day,
            end_minute_of_shoot_day=end_minute_of_shoot_day,
            title=new_entry.title,
            entry_kind=new_entry.entry_kind,
            shot_id=new_entry.shot_id,
            shot_setup_id=new_entry.shot_setup_id,
            is_locked=new_entry.is_locked,
            timeline_status="accepted",
        )

    def update_timeline_entry(
        self,
        *,
        plan_id: UUID,
        timeline_entry_id: UUID,
        entry_update: TimelineEntryUpdate,
    ) -> TimelineEntry:
        """Change the fields the person edited and keep every other field as stored.

        The stored function writes every editable field, so the service reads
        the stored row first and merges. A field that was not sent keeps its
        value: `model_fields_set` tells a sent field from a left-out one. The
        merged times are checked against each other, because a request may
        send only the end and the stored start must still come before it. A
        shot or setup block shows the name of what it points at, so its title
        and kind cannot be edited, and no edit changes which shot or setup a
        block stands for.

        Args:
            plan_id: The plan the block belongs to.
            timeline_entry_id: The block to change.
            entry_update: The edit, with only the changed fields set.

        Returns:
            The row after the change.

        Raises:
            TimelineEntryNotFound: The plan has no block with this id.
            TimelineRejected: The merged times do not end after they start or
                run past the schedule, the edit tries to clear a field that
                cannot be empty, or it tries to rename a shot or setup block.
        """
        stored_entry = self._find_entry(
            plan_id=plan_id, timeline_entry_id=timeline_entry_id
        )
        sent_fields = entry_update.model_fields_set
        for required_field_name in (
            "start_minute_of_shoot_day",
            "end_minute_of_shoot_day",
            "title",
            "entry_kind",
            "is_locked",
        ):
            if (
                required_field_name in sent_fields
                and getattr(entry_update, required_field_name) is None
            ):
                raise TimelineRejected(
                    detail=f"A block needs a {required_field_name.replace('_', ' ')}."
                )
        block_is_creative = stored_entry.entry_kind not in ACTIVITY_KINDS
        if block_is_creative and ("title" in sent_fields or "entry_kind" in sent_fields):
            raise TimelineRejected(
                detail="A shot or setup block shows the name of what it stands for, so it cannot be renamed here."
            )
        merged_entry = merge_sent_fields(stored_row=stored_entry, partial_update=entry_update)
        if merged_entry.end_minute_of_shoot_day <= merged_entry.start_minute_of_shoot_day:
            raise TimelineRejected(detail=ENDS_AFTER_START_MESSAGE)
        changed_entry = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_timeline_entry",
            parameters={
                "_plan_id": plan_id,
                "_timeline_entry_id": timeline_entry_id,
                "_start_minute_of_shoot_day": merged_entry.start_minute_of_shoot_day,
                "_end_minute_of_shoot_day": merged_entry.end_minute_of_shoot_day,
                "_title": merged_entry.title,
                "_entry_kind": merged_entry.entry_kind,
                "_is_locked": merged_entry.is_locked,
            },
            row_model=TimelineEntry,
        )
        if changed_entry is None:
            raise TimelineEntryNotFound
        return changed_entry

    def set_entry_times(
        self, *, plan_id: UUID, time_changes: TimelineTimeChanges
    ) -> list[TimelineEntry]:
        """Move or resize several blocks in one call, so a ripple or an Undo is all or nothing.

        A drag, a ripple that shifts the later shots, and Undo each send every
        block they change together. The stored function updates them in one
        statement, so a time that breaks a database check leaves every block
        where it was. Only times are written, so a move never changes the
        shot's creative setup or the location a block belongs to.

        A setup block is exactly the span of its shots' blocks, so the stored
        function ends by fitting every setup block to its shots. The screen sends a setup and its shots
        together when it moves a setup; if a setup were sent alone, it would
        snap back to where its shots are.

        Args:
            plan_id: The plan the blocks belong to.
            time_changes: Each block with its new start and end.

        Returns:
            The requested blocks and the blocks the fit changed (a setup block
            that grew or shrank), in their final state, in the order the database returned them.

        Raises:
            TimelineEntryNotFound: A block id is not a block of the plan.
            TimelineRejected: The same block appears twice in the batch.
        """
        changed_entry_ids = [change.timeline_entry_id for change in time_changes.changes]
        if len(changed_entry_ids) != len(set(changed_entry_ids)):
            raise TimelineRejected(detail="A block can only appear once in a move.")
        stored_entry_ids = {
            entry.timeline_entry_id for entry in self._list_every_entry(plan_id=plan_id)
        }
        for change in time_changes.changes:
            if change.timeline_entry_id not in stored_entry_ids:
                raise TimelineEntryNotFound
        time_changes_json = [
            {
                "timeline_entry_id": str(change.timeline_entry_id),
                "start_minute_of_shoot_day": change.start_minute_of_shoot_day,
                "end_minute_of_shoot_day": change.end_minute_of_shoot_day,
            }
            for change in time_changes.changes
        ]
        return self._db_service.call_sp_many(
            sp_name="planner.set_timeline_entry_times",
            parameters={
                "_plan_id": plan_id,
                "_time_changes": Jsonb(obj=time_changes_json),
            },
            row_model=TimelineEntry,
        )

    def set_timeline_entry_status(
        self, *, plan_id: UUID, timeline_entry_id: UUID, timeline_status: TimelineStatus
    ) -> TimelineEntry:
        """Accept a suggestion, dismiss it, or unschedule a block.

        `removed` only unschedules: the shot or setup the block stood for stays
        on the shot list. Bringing a block back (any status but `removed`) is
        refused when its shot or setup is already on the schedule in another
        block, or when its shot has been removed from the shot list.

        A setup block carries its shots' blocks along. Removing the setup
        block removes theirs, and bringing it back restores them where they
        were (the stored function does this). The other direction is refused:
        a shot block of a setup that is on the schedule cannot be unscheduled
        alone, because the setup block is exactly its shots. The person takes
        the whole setup off the schedule, or removes the shot from its setup
        on the shot list.

        Args:
            plan_id: The plan the block belongs to. A block of another plan is
                reported as missing.
            timeline_entry_id: The block to change.
            timeline_status: The status to set.

        Returns:
            The row after the change.

        Raises:
            TimelineEntryNotFound: The plan has no block with this id.
            TimelineRejected: The block cannot come back onto the schedule, or
                it is an accepted shot block inside a setup that is on the
                schedule and the status is `removed`.
        """
        stored_entry = self._find_entry(
            plan_id=plan_id, timeline_entry_id=timeline_entry_id
        )
        block_is_being_removed = timeline_status == "removed"
        block_is_being_restored = (
            not block_is_being_removed and stored_entry.timeline_status == "removed"
        )
        if block_is_being_removed or block_is_being_restored:
            shots, setups = self._load_shots_and_setups(plan_id=plan_id)
            if block_is_being_removed and _is_accepted_block_of_scheduled_setup(
                stored_entry=stored_entry,
                every_entry=self._list_every_entry(plan_id=plan_id),
                shots=shots,
            ):
                raise TimelineRejected(detail=SHOT_BLOCK_OF_SCHEDULED_SETUP_MESSAGE)
            if block_is_being_restored:
                other_entries = [
                    entry
                    for entry in self._list_every_entry(plan_id=plan_id)
                    if entry.timeline_entry_id != timeline_entry_id
                ]
                _require_shot_on_plan_and_not_scheduled(
                    shot_id=stored_entry.shot_id,
                    shots=shots,
                    every_entry=other_entries,
                )
                _require_setup_on_plan_and_not_scheduled(
                    shot_setup_id=stored_entry.shot_setup_id,
                    setups=setups,
                    every_entry=other_entries,
                )
        changed_entry = self._db_service.call_sp_one_or_none(
            sp_name="planner.set_timeline_entry_status",
            parameters={
                "_plan_id": plan_id,
                "_timeline_entry_id": timeline_entry_id,
                "_timeline_status": timeline_status,
            },
            row_model=TimelineEntry,
        )
        if changed_entry is None:
            raise TimelineEntryNotFound
        return changed_entry

    def suggest_timeline_entries(
        self, *, plan_id: UUID, suggestions: list[TimelineSuggestion]
    ) -> TimelineSuggestionOutcome:
        """Store the blocks Claude suggests as rows with status `suggested`.

        Nothing is on the schedule until the person presses Accept. Claude's
        clock times become minutes of the shoot day using the confirmed shoot
        window. A suggestion is skipped, with a reason Claude reads, when:

        - it ends at or before it starts;
        - it names a shot or setup that is not on the plan, because a shot block
          without a shot is meaningless;
        - it names a shot that belongs to a setup, because a setup's shots are
          timed through the setup block (Claude suggests the setup instead);
        - its shot or setup already has a block, or the person removed it (so
          Claude does not offer it again);
        - it is an activity with the same title as a block already on the
          schedule (suggested or accepted) at any time, or as a block the person
          removed at the same start. A block stored earlier in the same call
          counts too, so one answer cannot add two "Call time" blocks.

        A stored block that overlaps a block the person already accepted in the
        same location is reported as a warning and not refused, because overlap
        can be intentional and the person decides. The length of a suggested setup block is
        advisory: the stored block already ends where its shots end, 5
        minutes each from the suggested start
        (`_end_minute_of_setup_block_from_its_shots`), so the block the person
        sees is the block they get when they accept it and not a longer one
        that shrinks on Accept.

        Args:
            plan_id: The plan the suggestions are for.
            suggestions: The blocks Claude passed to the tool.

        Returns:
            The stored rows, the reasons for skipped blocks, and the overlap
            warnings.
        """
        shoot_window = find_confirmed_shoot_window(
            plan=self._plan_service.get_plan(plan_id=plan_id)
        )
        every_entry = self._list_every_entry(plan_id=plan_id)
        shot_list = self._shot_service.list_shot_list(plan_id=plan_id)
        shots, setups, locations = shot_list.shots, shot_list.setups, shot_list.locations
        outcome = TimelineSuggestionOutcome()
        for suggestion in suggestions:
            suggestion_label = (
                suggestion.title or suggestion.shot_title or suggestion.shot_setup_name
            )
            start_minute, end_minute = _convert_suggestion_to_minutes(
                suggestion=suggestion, shoot_window=shoot_window
            )
            if end_minute <= start_minute:
                outcome.skipped_reasons.append(
                    f"{suggestion_label} ends at or before it starts. {ENDS_AFTER_START_MESSAGE}"
                )
                continue
            suggestion_target = _resolve_suggestion_target(
                suggestion=suggestion,
                shots=shots,
                setups=setups,
                every_entry=every_entry,
                start_minute=start_minute,
            )
            if suggestion_target.skipped_reason is not None:
                outcome.skipped_reasons.append(suggestion_target.skipped_reason)
                continue
            shot_id = suggestion_target.shot_id
            shot_setup_id = suggestion_target.shot_setup_id
            if suggestion.entry_kind == "shot_setup":
                end_minute = _end_minute_of_setup_block_from_its_shots(
                    start_minute=start_minute,
                    shot_setup_id=shot_setup_id,
                    shots=shots,
                    suggested_end_minute=end_minute,
                )
            stored_entry = self._insert_entry_row(
                plan_id=plan_id,
                start_minute_of_shoot_day=start_minute,
                end_minute_of_shoot_day=end_minute,
                title=suggestion.title if suggestion.entry_kind in ACTIVITY_KINDS else None,
                entry_kind=suggestion.entry_kind,
                shot_id=shot_id,
                shot_setup_id=shot_setup_id,
                is_locked=False,
                timeline_status="suggested",
            )
            outcome.stored_entries.append(stored_entry)
            every_entry.append(stored_entry)
            stored_location_name = find_location_name_of_block(
                entry=stored_entry, shots=shots, setups=setups, locations=locations
            )
            outcome.stored_descriptions.append(
                f"{suggestion_label} "
                f"({format_minute_range_for_claude(start_minute_of_shoot_day=start_minute, end_minute_of_shoot_day=end_minute)}, "
                f"location {stored_location_name})"
            )
            accepted_entries_in_same_location = [
                entry
                for entry in every_entry
                if entry.timeline_status == "accepted"
                and find_location_name_of_block(
                    entry=entry, shots=shots, setups=setups, locations=locations
                )
                == stored_location_name
            ]
            for accepted_entry in accepted_entries_in_same_location:
                if _blocks_overlap(first_entry=stored_entry, second_entry=accepted_entry):
                    outcome.overlap_warnings.append(
                        f"{suggestion_label} "
                        f"({format_minute_range_for_claude(start_minute_of_shoot_day=start_minute, end_minute_of_shoot_day=end_minute)}) "
                        f"overlaps {_describe_entry_name(entry=accepted_entry, shots=shots, setups=setups)} "
                        f"({format_minute_range_for_claude(start_minute_of_shoot_day=accepted_entry.start_minute_of_shoot_day, end_minute_of_shoot_day=accepted_entry.end_minute_of_shoot_day)}) "
                        "in the same location, which the person already accepted."
                    )
            every_entry.append(stored_entry)
        return outcome

    def describe_timeline_context(self, *, plan_id: UUID) -> str:
        """Describe the plan's schedule, setups, and shots for Claude to read.

        Claude reads this before it suggests blocks, so it plans around the
        shots and setups the person has, uses their names exactly, and does not
        repeat a block already on the schedule or one the person removed. Ids are
        left out, because Claude never passes an id to a tool.

        Args:
            plan_id: The plan whose schedule is described.

        Returns:
            Text with three parts, after a short note on how the schedule works:
            every block with its local times, kind, location, name, lock, and
            status, the setups, and the shots with the setup each is in. A block whose shot or setup is no longer
            on the shot list is left out, because Claude has no name to give
            it and the shot cannot be suggested from the list anyway.
        """
        shot_list = self._shot_service.list_shot_list(plan_id=plan_id)
        shots, setups, locations = shot_list.shots, shot_list.setups, shot_list.locations
        shot_ids_on_list = {shot.shot_id for shot in shots}
        setup_ids_on_list = {setup.shot_setup_id for setup in setups}
        entry_lines: list[str] = []
        for entry in self._list_every_entry(plan_id=plan_id):
            names_a_shot_that_left_the_list = (
                entry.shot_id is not None and entry.shot_id not in shot_ids_on_list
            )
            names_a_setup_that_left_the_list = (
                entry.shot_setup_id is not None
                and entry.shot_setup_id not in setup_ids_on_list
            )
            if names_a_shot_that_left_the_list or names_a_setup_that_left_the_list:
                continue
            time_range = format_minute_range_for_claude(
                start_minute_of_shoot_day=entry.start_minute_of_shoot_day,
                end_minute_of_shoot_day=entry.end_minute_of_shoot_day,
            )
            lock_text = ", locked" if entry.is_locked else ""
            entry_name = _describe_entry_name(entry=entry, shots=shots, setups=setups)
            location_name = find_location_name_of_block(
                entry=entry, shots=shots, setups=setups, locations=locations
            )
            entry_lines.append(
                f"- {time_range} {entry_name} ({entry.entry_kind}, location "
                f"{location_name}{lock_text}, {entry.timeline_status})"
            )
        entries_text = join_bullet_lines(
            bullet_lines=entry_lines, empty_placeholder=NOTHING_YET_PLACEHOLDER
        )
        setup_lines = [f"- {setup.setup_name}" for setup in setups]
        setups_text = join_bullet_lines(
            bullet_lines=setup_lines, empty_placeholder=NONE_YET_PLACEHOLDER
        )
        setup_name_by_setup_id = {
            setup.shot_setup_id: setup.setup_name for setup in setups
        }
        shot_lines: list[str] = []
        for shot in shots:
            setup_text = (
                f", setup {setup_name_by_setup_id[shot.shot_setup_id]}"
                if shot.shot_setup_id in setup_name_by_setup_id
                else ", no setup"
            )
            shot_lines.append(f"- {shot.title} ({shot.shot_status}{setup_text})")
        shots_text = join_bullet_lines(
            bullet_lines=shot_lines, empty_placeholder=NOTHING_YET_PLACEHOLDER
        )
        return (
            f"{SCHEDULE_MODEL_NOTE}\n\n"
            "Blocks on the schedule, in local clock time. A block's location is the "
            "location of its setup, so you cannot choose it: Production is for "
            "activities and no location is for a setup or shot with none. A removed "
            f"block was dropped by the person, so do not suggest it again:\n{entries_text}\n\n"
            f"Setups on the shot list:\n{setups_text}\n\n"
            f"Shots on this plan:\n{shots_text}"
        )

    def describe_shot_schedule(self, *, plan_id: UUID) -> str:
        """Say where each shot and setup is on the shoot day, for Claude to read with the shot list.

        A shot has no time of its own, so `get_shot_context` adds this text to
        tell Claude which shots are already placed and which are not.

        Args:
            plan_id: The plan whose shots are described.

        Returns:
            One line for each shot with its own block or setup block, and a
            sentence when nothing is scheduled.
        """
        shots, setups = self._load_shots_and_setups(plan_id=plan_id)
        scheduled_entries = [
            entry
            for entry in self._list_every_entry(plan_id=plan_id)
            if _is_scheduled(entry=entry) and entry.entry_kind in ("shot", "shot_setup")
        ]
        scheduled_lines = [
            f"- {_describe_entry_name(entry=entry, shots=shots, setups=setups)}: "
            + format_minute_range_for_claude(
                start_minute_of_shoot_day=entry.start_minute_of_shoot_day,
                end_minute_of_shoot_day=entry.end_minute_of_shoot_day,
            )
            for entry in scheduled_entries
        ]
        if not scheduled_lines:
            return "Nothing is on the Shoot Day schedule yet. The person places shots there."
        return "On the Shoot Day schedule (local time):\n" + "\n".join(scheduled_lines)

    def _add_setup_block_with_shot_blocks(
        self,
        *,
        plan_id: UUID,
        new_entry: NewTimelineEntry,
        shot_count: int,
    ) -> TimelineEntry:
        """Store a setup block and a block for each of its shots.

        The stored function lays the shot blocks out, so this method only has
        to refuse a setup whose shots would not fit before the end of the
        schedule: a setup with shots takes `DEFAULT_SHOT_BLOCK_MINUTES` for each
        shot, one after another from the start, and a setup without shots takes
        the end the request sent, or `DEFAULT_BLOCK_MINUTES`.

        Args:
            plan_id: The plan the setup block is added to.
            new_entry: The setup block the person placed.
            shot_count: How many accepted shots the setup has.

        Returns:
            The stored setup block, as it is after it was fitted to its shots.

        Raises:
            TimelineRejected: The shots, or the empty block, would end after the
                end of the schedule.
        """
        start_minute_of_shoot_day = new_entry.start_minute_of_shoot_day
        if shot_count > 0:
            end_minute_of_shoot_day = start_minute_of_shoot_day + (
                DEFAULT_SHOT_BLOCK_MINUTES * shot_count
            )
            rejection_message = SETUP_ENDS_AFTER_SCHEDULE_MESSAGE
        elif new_entry.end_minute_of_shoot_day is None:
            end_minute_of_shoot_day = start_minute_of_shoot_day + DEFAULT_BLOCK_MINUTES
            rejection_message = BLOCK_ENDS_AFTER_SCHEDULE_MESSAGE
        else:
            end_minute_of_shoot_day = new_entry.end_minute_of_shoot_day
            rejection_message = BLOCK_ENDS_AFTER_SCHEDULE_MESSAGE
        if end_minute_of_shoot_day > MINUTES_IN_SCHEDULE:
            raise TimelineRejected(detail=rejection_message)
        return self._db_service.call_sp_one(
            sp_name="planner.insert_shot_setup_timeline_entry",
            parameters={
                "_plan_id": plan_id,
                "_shot_setup_id": new_entry.shot_setup_id,
                "_start_minute_of_shoot_day": start_minute_of_shoot_day,
                "_end_minute_of_shoot_day": end_minute_of_shoot_day,
                "_is_locked": new_entry.is_locked,
            },
            row_model=TimelineEntry,
        )

    def _find_entry(self, *, plan_id: UUID, timeline_entry_id: UUID) -> TimelineEntry:
        """Read the stored row of one block of the plan, or raise when the plan has none."""
        for entry in self._list_every_entry(plan_id=plan_id):
            if entry.timeline_entry_id == timeline_entry_id:
                return entry
        raise TimelineEntryNotFound

    def _load_shots_and_setups(
        self, *, plan_id: UUID
    ) -> tuple[list[Shot], list[ShotSetup]]:
        """Read the plan's shots and setups in one shot-list load.

        `list_shot_list` already reads the shots, the setups, and the
        locations. Calling `list_shots` as well reads the shots a second time,
        which the day tools were doing on every suggestion. Methods that also
        need the locations call `list_shot_list` themselves.

        Args:
            plan_id: The plan whose shot list is read.

        Returns:
            The shots and the setups, in display order.
        """
        shot_list = self._shot_service.list_shot_list(plan_id=plan_id)
        return shot_list.shots, shot_list.setups

    def _list_every_entry(self, *, plan_id: UUID) -> list[TimelineEntry]:
        """Read every block of the plan, removed ones included, by calling `planner.list_timeline_entries`."""
        return self._db_service.call_sp_many(
            sp_name="planner.list_timeline_entries",
            parameters={"_plan_id": plan_id},
            row_model=TimelineEntry,
        )

    def _insert_entry_row(
        self,
        *,
        plan_id: UUID,
        start_minute_of_shoot_day: int,
        end_minute_of_shoot_day: int,
        title: str | None,
        entry_kind: TimelineEntryKind,
        shot_id: UUID | None,
        shot_setup_id: UUID | None,
        is_locked: bool,
        timeline_status: TimelineStatus,
    ) -> TimelineEntry:
        """Store one row by calling `planner.insert_timeline_entry`."""
        return self._db_service.call_sp_one(
            sp_name="planner.insert_timeline_entry",
            parameters={
                "_plan_id": plan_id,
                "_start_minute_of_shoot_day": start_minute_of_shoot_day,
                "_end_minute_of_shoot_day": end_minute_of_shoot_day,
                "_title": title,
                "_entry_kind": entry_kind,
                "_shot_id": shot_id,
                "_shot_setup_id": shot_setup_id,
                "_is_locked": is_locked,
                "_timeline_status": timeline_status,
            },
            row_model=TimelineEntry,
        )


def _convert_suggestion_to_minutes(*, suggestion: TimelineSuggestion, shoot_window: ShootWindowTimes | None
) -> tuple[int, int]:
    """Turn the two clock times Claude wrote into minutes of the shoot day."""
    start_minute = minute_of_shoot_day_for_clock_time(
        clock_time=suggestion.starts_at_local, shoot_window=shoot_window
    )
    end_minute = minute_of_shoot_day_for_clock_time(
        clock_time=suggestion.ends_at_local, shoot_window=shoot_window
    )
    return start_minute, end_minute


def _describe_repeat_reason(*, label: str, previous_entries: list[TimelineEntry]
) -> str | None:
    """Say why a suggestion repeats a stored block, or None when it is new.

    A block still on the schedule (or waiting for an answer) is a repeat,
    and so is one the person removed, which must not be offered again.
    """
    if any(_is_scheduled(entry=entry) for entry in previous_entries):
        return (
            f"{label} is already on the schedule. To change its time, change that "
            "block instead of suggesting a new one."
        )
    if previous_entries:
        return f"{label} was removed by the person, so it is not suggested again."
    return None


def _describe_entry_name(*, entry: TimelineEntry, shots: list[Shot], setups: list[ShotSetup]
) -> str:
    """Name a block the way the chart does: an activity's title, or the shot's or setup's name."""
    if entry.shot_id is not None:
        for shot in shots:
            if shot.shot_id == entry.shot_id:
                return shot.title
        return "a shot that is no longer on the list"
    if entry.shot_setup_id is not None:
        for setup in setups:
            if setup.shot_setup_id == entry.shot_setup_id:
                return f"setup {setup.setup_name}"
        return "a setup that no longer exists"
    return entry.title or "an unnamed block"


def _require_shot_on_plan_and_not_scheduled(
    *,
    shot_id: UUID | None,
    shots: list[Shot],
    every_entry: list[TimelineEntry],
) -> Shot | None:
    """Find the shot a block names, refusing a shot that is off the plan or already scheduled.

    A foreign key can check that the shot row exists, but not that it
    belongs to the same plan, so the service checks. A shot has at most one
    block on the schedule (`uq_timeline_entry_active_shot`), so a second
    block for the same shot is refused with a sentence the screen can show.

    Args:
        shot_id: The shot the block names, or None for a block that has none.
        shots: The suggested and accepted shots of the plan.
        every_entry: Every stored block of the plan to compare against.

    Returns:
        The shot, or None when the block names no shot.

    Raises:
        TimelineRejected: The shot is not on the plan, or already has a block.
    """
    if shot_id is None:
        return None
    shot = next((shot for shot in shots if shot.shot_id == shot_id), None)
    if shot is None:
        raise TimelineRejected(detail="That shot is not on this plan.")
    if any(
        entry.shot_id == shot_id and _is_scheduled(entry=entry) for entry in every_entry
    ):
        raise TimelineRejected(detail="That shot is already on the schedule.")
    return shot


def _require_setup_on_plan_and_not_scheduled(
    *,
    shot_setup_id: UUID | None,
    setups: list[ShotSetup],
    every_entry: list[TimelineEntry],
) -> ShotSetup | None:
    """Find the setup a block names, refusing a setup that is off the plan or already scheduled.

    Args:
        shot_setup_id: The setup the block names, or None for a block that has none.
        setups: The plan's setups.
        every_entry: Every stored block of the plan to compare against.

    Returns:
        The setup, or None when the block names no setup.

    Raises:
        TimelineRejected: The setup is not on the plan, or already has a block.
    """
    if shot_setup_id is None:
        return None
    setup = next(
        (setup for setup in setups if setup.shot_setup_id == shot_setup_id), None
    )
    if setup is None:
        raise TimelineRejected(detail="That setup is not on this plan.")
    if any(
        entry.shot_setup_id == shot_setup_id and _is_scheduled(entry=entry)
        for entry in every_entry
    ):
        raise TimelineRejected(detail="That setup is already on the schedule.")
    return setup


def _resolve_suggestion_target(
    *,
    suggestion: TimelineSuggestion,
    shots: list[Shot],
    setups: list[ShotSetup],
    every_entry: list[TimelineEntry],
    start_minute: int,
) -> SuggestionTarget:
    """Find the shot or setup a suggestion names, or the reason it cannot be stored.

    Args:
        suggestion: The suggestion being stored.
        shots: The suggested and accepted shots of the plan.
        setups: The plan's setups.
        every_entry: Every stored block of the plan, removed ones included.
        start_minute: The suggestion's start, used to spot an activity the
            person removed at that time.

    Returns:
        The shot or setup the block times, or the reason it is skipped. An
        activity is a repeat when a block with the same title is on the
        schedule (suggested or accepted) at any time, because a second "Call
        time" or "Lunch" at a shifted time is the same activity moved, not a
        new one; it is also a repeat when the person removed a block with that
        title at the same start.
    """
    if suggestion.entry_kind == "shot":
        assert suggestion.shot_title is not None
        shot = find_item_with_same_name(
            items=shots,
            name=suggestion.shot_title,
            read_name=lambda shot: shot.title,
        )
        if shot is None:
            return SuggestionTarget(
                skipped_reason=f"{suggestion.shot_title} is not on the plan's shot list, so it was not scheduled."
            )
        previous_entries = [
            entry for entry in every_entry if entry.shot_id == shot.shot_id
        ]
        if shot.shot_setup_id is not None:
            setup_name = next(
                (
                    setup.setup_name
                    for setup in setups
                    if setup.shot_setup_id == shot.shot_setup_id
                ),
                "its setup",
            )
            return SuggestionTarget(
                skipped_reason=f"{suggestion.shot_title} is a shot of setup {setup_name}, so it is "
                f"timed through that setup. Suggest the setup {setup_name} as a block "
                "instead of its shot."
            )
        skipped_reason = _describe_repeat_reason(
            label=suggestion.shot_title, previous_entries=previous_entries
        )
        return SuggestionTarget(skipped_reason=skipped_reason, shot_id=shot.shot_id)
    if suggestion.entry_kind == "shot_setup":
        assert suggestion.shot_setup_name is not None
        setup = find_item_with_same_name(
            items=setups,
            name=suggestion.shot_setup_name,
            read_name=lambda setup: setup.setup_name,
        )
        if setup is None:
            return SuggestionTarget(
                skipped_reason=f"{suggestion.shot_setup_name} is not a setup on the plan, so it was not scheduled."
            )
        previous_entries = [
            entry for entry in every_entry if entry.shot_setup_id == setup.shot_setup_id
        ]
        skipped_reason = _describe_repeat_reason(
            label=suggestion.shot_setup_name, previous_entries=previous_entries
        )
        return SuggestionTarget(
            skipped_reason=skipped_reason, shot_setup_id=setup.shot_setup_id
        )
    assert suggestion.title is not None
    titled_entries = [entry for entry in every_entry if entry.title is not None]
    entries_with_same_title = list_items_with_same_name(
        items=titled_entries,
        name=suggestion.title,
        read_name=lambda entry: entry.title or "",
    )
    scheduled_entries_with_same_title = [
        entry for entry in entries_with_same_title if _is_scheduled(entry=entry)
    ]
    removed_entries_at_same_start = [
        entry
        for entry in entries_with_same_title
        if not _is_scheduled(entry=entry)
        and entry.start_minute_of_shoot_day == start_minute
    ]
    skipped_reason = _describe_repeat_reason(
        label=suggestion.title,
        previous_entries=scheduled_entries_with_same_title + removed_entries_at_same_start,
    )
    return SuggestionTarget(skipped_reason=skipped_reason)
