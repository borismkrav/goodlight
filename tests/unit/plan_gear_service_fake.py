"""A `PlanGearService` stand-in for the tool registry tests.

`ToolRegistryService` reads and stores a plan's kit list through
`PlanGearService`. The fake returns what a test sets and records every call,
so those tests check what the tool asked for without a database.
"""

from uuid import UUID

from backend.plan.plan_gear_service import PlanGearSuggestionOutcome
from backend.schemas.plan_gear_models import PlanGearSuggestion


class FakePlanGearService:
    """Returns the context text and outcome a test sets, and records what the tools asked for.

    Attributes:
        context_text: What `describe_plan_gear_context` returns.
        suggestion_outcome: What `suggest_plan_gear` returns.
        suggested_for: Every `(plan_id, person_id)` passed to `suggest_plan_gear`.
    """

    def __init__(self) -> None:
        """Start with an empty context and outcome, and no recorded calls."""
        self.context_text = "Gear the person owns:\n- nothing yet"
        self.suggestion_outcome = PlanGearSuggestionOutcome()
        self.suggested_for: list[tuple[UUID, UUID]] = []

    def describe_plan_gear_context(self, *, plan_id: UUID, person_id: UUID) -> str:
        """Return the context text the test set."""
        return self.context_text

    def suggest_plan_gear(
        self, *, plan_id: UUID, person_id: UUID, suggestions: list[PlanGearSuggestion]
    ) -> PlanGearSuggestionOutcome:
        """Record the call and return the outcome the test set."""
        self.suggested_for.append((plan_id, person_id))
        return self.suggestion_outcome
