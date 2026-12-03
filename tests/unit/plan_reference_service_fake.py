"""A `PlanReferenceService` stand-in for the tool registry tests.

`ToolRegistryService` reads a plan's mood board through
`PlanReferenceService`. The fake returns the text a test sets and records the
plan it was asked about, so those tests check what the tool asked for without
a database.
"""

from uuid import UUID


class FakePlanReferenceService:
    """Returns the description a test sets and records which plan the tool asked about.

    Attributes:
        description_text: What `describe_references_for_claude` returns.
        described_plan_ids: Every plan id passed to `describe_references_for_claude`.
    """

    def __init__(self) -> None:
        """Start with an empty board description and no recorded calls."""
        self.description_text = "The mood board has no references yet."
        self.described_plan_ids: list[UUID] = []

    def describe_references_for_claude(self, *, plan_id: UUID) -> str:
        """Record the plan and return the description the test set."""
        self.described_plan_ids.append(plan_id)
        return self.description_text
