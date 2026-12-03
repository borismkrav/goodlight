-- `planner.get_plan_person_id`: return the person who owns one plan.
--
-- `PlanService.assert_plan_owned_by` calls this through
-- `DbService.call_sp_one_or_none` before a route reads or changes the plan.
-- The route only needs the owner, so this does not load the plan's sessions or
-- price them. Zero rows mean the id is unknown, which the Python side
-- reports as `PlanNotFound`, the same answer as a plan owned by someone else.
--
-- `_plan_id` is the argument. A bare `plan_id` in the `WHERE` would be the
-- column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.get_plan_person_id(uuid);

CREATE FUNCTION planner.get_plan_person_id(
    _plan_id uuid
)
RETURNS TABLE (
    person_id uuid
)
LANGUAGE sql
STABLE
AS $$
    SELECT planner.plan.person_id
    FROM planner.plan
    WHERE planner.plan.plan_id = _plan_id;
$$;
