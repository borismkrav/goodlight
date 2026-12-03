"""A `PlanService` stand-in for the plan content route tests.

The shot, timeline, gear, note and reference routers each ask `PlanService`
whether the caller owns the plan before they touch its content. This fake
answers that one question without a database, so a route test only has to
say which plan exists.
"""

from uuid import UUID

from backend.plan.plan_service import PlanNotFound


class OwnedPlanService:
    """Owns one plan and reports every other plan as missing.

    Attributes:
        owned_plan_id: The only plan id `assert_plan_owned_by` accepts.
    """

    def __init__(self, *, owned_plan_id: UUID) -> None:
        """Remember the one plan this fake owns."""
        self.owned_plan_id = owned_plan_id

    def assert_plan_owned_by(self, *, plan_id: UUID, person_id: UUID) -> None:
        """Accept the owned plan, and raise `PlanNotFound` for every other plan."""
        if plan_id != self.owned_plan_id:
            raise PlanNotFound
