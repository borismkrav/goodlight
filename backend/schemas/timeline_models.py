"""Shared models for a plan's shoot-day schedule: the stored rows, the request bodies, and Claude's suggestions.

These are pure Pydantic models with no I/O. `TimelineEntry` is one row of
`planner.timeline_entry`, a block on the schedule. `Timeline` is what the
Shoot Day tab loads: the blocks. `NewTimelineEntry`, `TimelineEntryUpdate`,
`TimelineTimeChanges`, and `TimelineStatusChange` are the bodies the tab sends.
No model holds the chart row a block is drawn in: that row is worked out from the
block's setup location, so changing a setup's location moves its blocks.
`TimelineSuggestions` is what Claude passes to the `suggest_day_timeline` tool.
The words for the kind of block (`TimelineEntryKind`) and the rule that a block
ends after it starts live here once, so the route, the tool, and the database
checks name the same kinds and enforce the same rule.

Every time stored here is a number of minutes counted from midnight at the start
of the plan's shoot date, in the shoot city (`MinuteOfShootDay`). Counting minutes
lets a block run past midnight, and it has no time zone. Claude is the one
exception: it writes clock times (`17:30`), and `TimelineService` turns them into
minutes using the plan's shoot window.
"""

from datetime import datetime, time
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    Field,
    StringConstraints,
    model_validator,
)

# What a block of the shoot day is. `shot` and `shot_setup` are creative blocks
# that stand for a shot or a setup of the shot list. The rest are production
# activities. The screen picks an icon and a color from the kind.
TimelineActivityKind = Literal[
    "arrive", "lighting_setup", "travel", "break", "packup", "other"
]
TimelineEntryKind = Literal[
    "shot",
    "shot_setup",
    "arrive",
    "lighting_setup",
    "travel",
    "break",
    "packup",
    "other",
]
TimelineStatus = Literal["suggested", "accepted", "removed"]

# The kinds that are production activities, written once so a check such as
# "this edit turns an activity into another activity" does not repeat the list.
ACTIVITY_KINDS: frozenset[str] = frozenset(
    {"arrive", "lighting_setup", "travel", "break", "packup", "other"}
)

# The schedule runs from midnight at the start of the shoot date to the midnight
# that ends the next day. A block starts and ends on any whole minute.
MINUTES_IN_SCHEDULE = 2880
# How long a block is when nothing else says: no end sent, and it is an activity
# or a setup with no shots.
DEFAULT_BLOCK_MINUTES = 30
# How long a new shot block is. The person stretches it on the chart, and a
# setup block is the span of its shots' blocks. The screen mirrors this number.
DEFAULT_SHOT_BLOCK_MINUTES = 5

ENDS_AFTER_START_MESSAGE = "A block must end after it starts."


def _require_clock_time_on_whole_minute(clock_time: time) -> time:
    """Refuse a clock time that has seconds.

    Claude writes `17:30`, not minutes, so the check is on the clock time. The
    schedule counts whole minutes, so a second or a fraction of one cannot be
    stored.

    Args:
        clock_time: The time Claude sent.

    Returns:
        The same time, when it is on a whole minute.

    Raises:
        ValueError: The time has seconds.
    """
    if clock_time.second != 0 or clock_time.microsecond != 0:
        raise ValueError("A time must be a whole minute, such as 17:30 or 17:35.")
    return clock_time


# Minutes counted from midnight at the start of the shoot date. 1020 is 17:00 on
# the shoot date and 1500 is 01:00 the next morning. The range is the two days
# the database check allows.
MinuteOfShootDay = Annotated[int, Field(ge=0, le=MINUTES_IN_SCHEDULE)]

# A clock time Claude writes, such as `17:30`. `TimelineService` turns it into a
# `MinuteOfShootDay`.
ClockTimeOnWholeMinute = Annotated[
    time, AfterValidator(_require_clock_time_on_whole_minute)
]

# A title or a name with the spaces around it removed, at least one character
# long, so a blank title is a 422 and never reaches the database check.
TimelineTitle = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]


class TimelineEntry(BaseModel):
    """One row from `planner.timeline_entry`: one block on one plan's shoot day.

    Attributes:
        timeline_entry_id: The row's id.
        plan_id: The plan the block is on.
        start_minute_of_shoot_day: Minutes from midnight on the shoot date to the
            start of the block.
        end_minute_of_shoot_day: Minutes from midnight on the shoot date to the
            end, later than the start. It may be past 1440 when the block runs
            past midnight.
        title: The name of an activity, or None for a `shot` or `shot_setup`
            block, which shows the name of what it points at.
        entry_kind: What the block is.
        shot_id: The shot a `shot` block stands for, or None.
        shot_setup_id: The setup a `shot_setup` block stands for, or None.
        is_locked: True when a ripple must not move the block.
        timeline_status: `suggested` (Claude proposed it), `accepted` (it is on
            the schedule), or `removed` (the person unscheduled it).
        created_at: When the row was added.
    """

    timeline_entry_id: UUID
    plan_id: UUID
    start_minute_of_shoot_day: int
    end_minute_of_shoot_day: int
    title: str | None
    entry_kind: TimelineEntryKind
    shot_id: UUID | None
    shot_setup_id: UUID | None
    is_locked: bool
    timeline_status: TimelineStatus
    created_at: datetime


class Timeline(BaseModel):
    """What the Shoot Day tab loads: the plan's blocks.

    Attributes:
        entries: The suggested and accepted blocks, earliest first.
    """

    entries: list[TimelineEntry]


class NewTimelineEntry(BaseModel):
    """The body of the request that puts one block on the schedule.

    One shape covers all three kinds. A `shot` block sends `shot_id`, a
    `shot_setup` block sends `shot_setup_id`, and an activity sends `title`. The
    service fills in what is missing: the end (5 minutes for a shot, 30 minutes for an
    activity). A setup
    block ignores the end when the setup has shots: the service puts a
    5-minute block for each shot one after another from the start, and the
    setup block is exactly as long as they are.

    Attributes:
        entry_kind: What the block is.
        start_minute_of_shoot_day: Where the block starts.
        end_minute_of_shoot_day: Where the block ends, or None to let the
            service pick a length.
        shot_id: The shot a `shot` block stands for.
        shot_setup_id: The setup a `shot_setup` block stands for.
        title: The name of an activity.
        is_locked: True to make the block an anchor a ripple cannot move.
    """

    entry_kind: TimelineEntryKind
    start_minute_of_shoot_day: MinuteOfShootDay
    end_minute_of_shoot_day: MinuteOfShootDay | None = None
    shot_id: UUID | None = None
    shot_setup_id: UUID | None = None
    title: TimelineTitle | None = None
    is_locked: bool = False

    @model_validator(mode="after")
    def check_block_matches_its_kind(self) -> "NewTimelineEntry":
        """Reject a block whose ids and title do not fit its kind, or that ends before it starts.

        The database has the same rules (`ck_timeline_entry_kind_matches_references`
        and `ck_timeline_entry_ends_after_start`). Checking here turns the
        mistake into a 422 the screen can show instead of a database error.
        """
        if self.entry_kind == "shot":
            kind_is_consistent = (
                self.shot_id is not None
                and self.shot_setup_id is None
                and self.title is None
            )
            kind_message = "A shot block needs a shot_id and no setup or title."
        elif self.entry_kind == "shot_setup":
            kind_is_consistent = (
                self.shot_setup_id is not None
                and self.shot_id is None
                and self.title is None
            )
            kind_message = "A setup block needs a shot_setup_id and no shot or title."
        else:
            kind_is_consistent = (
                self.shot_id is None
                and self.shot_setup_id is None
                and self.title is not None
            )
            kind_message = "An activity needs a title and no shot or setup."
        if not kind_is_consistent:
            raise ValueError(kind_message)
        if (
            self.end_minute_of_shoot_day is not None
            and self.end_minute_of_shoot_day <= self.start_minute_of_shoot_day
        ):
            raise ValueError(ENDS_AFTER_START_MESSAGE)
        return self


class TimelineEntryUpdate(BaseModel):
    """The body of the request that edits a block. Only the fields sent change.

    A field that is left out keeps its stored value. The service tells a field
    that was sent from one that was left out with `model_fields_set`. The two
    times are checked against each other after they are merged with the stored
    row, because a request may send only one of them. The shot or setup a block
    stands for is not editable: to schedule a different shot, the person
    unschedules this block and adds another.

    Attributes:
        start_minute_of_shoot_day: The new start.
        end_minute_of_shoot_day: The new end.
        title: The new name of an activity.
        entry_kind: The new kind of an activity. A shot or setup block cannot
            change kind.
        is_locked: The new lock.
    """

    start_minute_of_shoot_day: MinuteOfShootDay | None = None
    end_minute_of_shoot_day: MinuteOfShootDay | None = None
    title: TimelineTitle | None = None
    entry_kind: TimelineActivityKind | None = None
    is_locked: bool | None = None


class TimelineTimeChange(BaseModel):
    """One block's new times inside a batch.

    Attributes:
        timeline_entry_id: The block to move or resize.
        start_minute_of_shoot_day: The new start.
        end_minute_of_shoot_day: The new end, later than the start.
    """

    timeline_entry_id: UUID
    start_minute_of_shoot_day: MinuteOfShootDay
    end_minute_of_shoot_day: MinuteOfShootDay

    @model_validator(mode="after")
    def check_block_ends_after_it_starts(self) -> "TimelineTimeChange":
        """Reject a change that ends a block at or before its start."""
        if self.end_minute_of_shoot_day <= self.start_minute_of_shoot_day:
            raise ValueError(ENDS_AFTER_START_MESSAGE)
        return self


class TimelineTimeChanges(BaseModel):
    """The body of the request that moves or resizes several blocks at once.

    A drag, a ripple that shifts later shots, and Undo all send one batch, so the
    schedule is never left half-moved.

    Attributes:
        changes: The blocks and their new times.
    """

    changes: list[TimelineTimeChange] = Field(min_length=1, max_length=200)


class TimelineStatusChange(BaseModel):
    """The body of the request that accepts, dismisses, or unschedules a block.

    Attributes:
        timeline_status: The status to set. `removed` unschedules the block and
            leaves the shot or setup it stood for on the shot list.
    """

    timeline_status: TimelineStatus


class TimelineSuggestion(BaseModel):
    """One block Claude suggests, as it passes it to `suggest_day_timeline`.

    Claude never sees ids. A shot or a setup is named, and the service finds the
    row. Claude writes clock times (`17:30`); a time before the start of a window
    that runs past midnight is read as the next morning.

    Attributes:
        entry_kind: What the block is: a `shot`, a whole `shot_setup`, or an
            activity.
        starts_at_local: The clock time the block starts, on a whole minute.
        ends_at_local: The clock time the block ends, on a whole minute. For a
            setup block it is advisory: the setup block is rebuilt from its
            shots (5 minutes each) when the person accepts it.
        title: The name of an activity, such as `Arrive and scout the pier`. Left
            out for a shot or setup block.
        shot_title: The title of the shot, copied exactly from `get_day_context`.
            Needed for a `shot` block.
        shot_setup_name: The name of the setup, copied exactly from
            `get_day_context`. Needed for a `shot_setup` block.
        reason: One short sentence on why the block is there, which Claude says
            to the person in its reply.
    """

    entry_kind: TimelineEntryKind
    starts_at_local: ClockTimeOnWholeMinute
    ends_at_local: ClockTimeOnWholeMinute
    title: TimelineTitle | None = None
    shot_title: str | None = Field(default=None, max_length=120)
    shot_setup_name: str | None = Field(default=None, max_length=80)
    reason: str = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def check_suggestion_names_what_its_kind_needs(self) -> "TimelineSuggestion":
        """Reject a suggestion that does not name the shot, setup, or title its kind needs."""
        if self.entry_kind == "shot" and self.shot_title is None:
            raise ValueError("A shot block needs shot_title.")
        if self.entry_kind == "shot_setup" and self.shot_setup_name is None:
            raise ValueError("A setup block needs shot_setup_name.")
        if self.entry_kind in ACTIVITY_KINDS and self.title is None:
            raise ValueError("An activity needs a title.")
        return self


class TimelineSuggestions(BaseModel):
    """The arguments of the `suggest_day_timeline` tool.

    Attributes:
        entries: The blocks to suggest, at most fifteen.
    """

    entries: list[TimelineSuggestion] = Field(min_length=1, max_length=15)
