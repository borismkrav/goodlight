"""Test helpers for shots: a row builder and a `ShotService` stand-in for the tool registry tests.

`build_shot_row` makes one `Shot` with every field filled, so a test names only
the fields it cares about and does not break each time a column is added.
`ToolRegistryService` reads and stores a plan's shot list through
`ShotService`. `FakeShotService` returns what a test sets and records every
call, so those tests check what the tool asked for without a database.
"""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from backend.plan.shot_service import ShotSuggestionOutcome
from backend.schemas.shot_models import (
    Shot,
    ShotCaptureStatus,
    ShotStatus,
    ShotSuggestion,
    ShotType,
)

DEFAULT_SHOT_CREATED_AT = datetime(year=2026, month=10, day=19, tzinfo=UTC)


def build_shot_row(
    *,
    plan_id: UUID,
    title: str = "Skyline",
    shot_id: UUID | None = None,
    shot_setup_id: UUID | None = None,
    sequence: int = 1,
    description: str | None = None,
    shot_type: ShotType | None = None,
    pose: str | None = None,
    lighting: str | None = None,
    plan_gear_ids: list[UUID] | None = None,
    capture_status: ShotCaptureStatus = "planned",
    captured_at: datetime | None = None,
    shot_status: ShotStatus = "accepted",
    reference_image_updated_at: datetime | None = None,
    created_at: datetime = DEFAULT_SHOT_CREATED_AT,
) -> Shot:
    """Return one `Shot` row, with a new random id unless the test passes one.

    Args:
        plan_id: The plan the shot is on.
        title: The shot's title.
        shot_id: The shot's id, or None to make a new one.
        shot_setup_id: The setup the shot is in, or None.
        sequence: The shot's place inside its setup.
        description: The shot's notes.
        shot_type: The framing preset.
        pose: The pose note, or None.
        lighting: The lighting note, or None.
        plan_gear_ids: The kit items planned for the shot, or None for none.
        capture_status: How far the shot has got on the shoot day.
        captured_at: When the shot was marked captured, or None.
        shot_status: Whether the shot is suggested, accepted, or removed.
        reference_image_updated_at: When the reference picture was stored, or
            None for a shot without one.
        created_at: When the row was added.

    Returns:
        The row.
    """
    return Shot(
        shot_id=uuid4() if shot_id is None else shot_id,
        plan_id=plan_id,
        shot_setup_id=shot_setup_id,
        sequence=sequence,
        title=title,
        description=description,
        shot_type=shot_type,
        pose=pose,
        lighting=lighting,
        plan_gear_ids=[] if plan_gear_ids is None else plan_gear_ids,
        capture_status=capture_status,
        captured_at=captured_at,
        shot_status=shot_status,
        reference_image_updated_at=reference_image_updated_at,
        created_at=created_at,
    )


class FakeShotService:
    """Returns the context text and outcome a test sets, and records what the tools asked for.

    Attributes:
        context_text: What `describe_shot_context` returns.
        suggestion_outcome: What `suggest_shots` returns.
        suggested_for: Every `plan_id` passed to `suggest_shots`.
    """

    def __init__(self) -> None:
        """Start with an empty context and outcome, and no recorded calls."""
        self.context_text = "Kit items on this plan:\n- nothing yet"
        self.suggestion_outcome = ShotSuggestionOutcome()
        self.suggested_for: list[UUID] = []

    def describe_shot_context(self, *, plan_id: UUID) -> str:
        """Return the context text the test set."""
        return self.context_text

    def suggest_shots(
        self, *, plan_id: UUID, suggestions: list[ShotSuggestion]
    ) -> ShotSuggestionOutcome:
        """Record the call and return the outcome the test set."""
        self.suggested_for.append(plan_id)
        return self.suggestion_outcome
