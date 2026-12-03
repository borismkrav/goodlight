"""Test helpers for the shoot-day schedule: row builders and a `TimelineService` stand-in for the tool registry tests.

`build_timeline_entry_row` makes one row with every field filled, so a test
names only the fields it cares about and does not break each time a column is
added. `ToolRegistryService` reads and stores a
plan's shoot-day schedule through `TimelineService`. `FakeTimelineService`
returns what a test sets and records every call, so those tests check what the
tool asked for without a database.
"""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from backend.plan.timeline_service import TimelineSuggestionOutcome
from backend.schemas.timeline_models import (
    TimelineEntry,
    TimelineEntryKind,
    TimelineStatus,
    TimelineSuggestion,
)

DEFAULT_TIMELINE_CREATED_AT = datetime(year=2026, month=10, day=19, tzinfo=UTC)


def build_timeline_entry_row(
    *,
    plan_id: UUID,
    timeline_entry_id: UUID | None = None,
    start_minute_of_shoot_day: int = 1020,
    end_minute_of_shoot_day: int = 1050,
    title: str | None = "Arrive and scout",
    entry_kind: TimelineEntryKind = "arrive",
    shot_id: UUID | None = None,
    shot_setup_id: UUID | None = None,
    is_locked: bool = False,
    timeline_status: TimelineStatus = "accepted",
    created_at: datetime = DEFAULT_TIMELINE_CREATED_AT,
) -> TimelineEntry:
    """Return one `TimelineEntry` row, an accepted 17:00 activity unless the test says otherwise.

    Args:
        plan_id: The plan the block is on.
        timeline_entry_id: The block's id, or None to make a new one.
        start_minute_of_shoot_day: Minutes from midnight on the shoot date to the start.
        end_minute_of_shoot_day: Minutes from midnight on the shoot date to the end.
        title: The activity's name, or None for a shot or setup block.
        entry_kind: What the block is.
        shot_id: The shot a `shot` block stands for, or None.
        shot_setup_id: The setup a `shot_setup` block stands for, or None.
        is_locked: True for an anchor a ripple cannot move.
        timeline_status: Whether the block is suggested, accepted, or removed.
        created_at: When the row was added.

    Returns:
        The row.
    """
    return TimelineEntry(
        timeline_entry_id=uuid4() if timeline_entry_id is None else timeline_entry_id,
        plan_id=plan_id,
        start_minute_of_shoot_day=start_minute_of_shoot_day,
        end_minute_of_shoot_day=end_minute_of_shoot_day,
        title=title,
        entry_kind=entry_kind,
        shot_id=shot_id,
        shot_setup_id=shot_setup_id,
        is_locked=is_locked,
        timeline_status=timeline_status,
        created_at=created_at,
    )


class FakeTimelineService:
    """Returns the context text and outcome a test sets, and records what the tools asked for.

    Attributes:
        context_text: What `describe_timeline_context` returns.
        shot_schedule_text: What `describe_shot_schedule` returns.
        suggestion_outcome: What `suggest_timeline_entries` returns.
        suggested_for: Every `plan_id` passed to `suggest_timeline_entries`.
        received_suggestions: Every suggestion list passed to `suggest_timeline_entries`.
    """

    def __init__(self) -> None:
        """Start with an empty context and outcome, and no recorded calls."""
        self.context_text = "Blocks on the schedule:\n- none yet"
        self.shot_schedule_text = (
            "Nothing is on the Shoot Day schedule yet. The person places shots there."
        )
        self.suggestion_outcome = TimelineSuggestionOutcome()
        self.suggested_for: list[UUID] = []
        self.received_suggestions: list[list[TimelineSuggestion]] = []

    def describe_timeline_context(self, *, plan_id: UUID) -> str:
        """Return the context text the test set."""
        return self.context_text

    def describe_shot_schedule(self, *, plan_id: UUID) -> str:
        """Return the shot schedule text the test set."""
        return self.shot_schedule_text

    def suggest_timeline_entries(
        self, *, plan_id: UUID, suggestions: list[TimelineSuggestion]
    ) -> TimelineSuggestionOutcome:
        """Record the call and return the outcome the test set."""
        self.suggested_for.append(plan_id)
        self.received_suggestions.append(suggestions)
        return self.suggestion_outcome
