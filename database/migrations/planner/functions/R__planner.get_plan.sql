-- `planner.get_plan`: return the plan with this id and its current pairing.
--
-- `PlanService._load_plan` calls this through `DbService.call_sp_one_or_none`.
-- It returns zero rows when the id is unknown; the Python side turns an empty
-- result into `PlanNotFound`. `STABLE` tells Postgres the function only
-- reads, so the planner may call it fewer times inside one statement.
--
-- The row is `planner.plans_with_current_pairing`: the plan plus the schedule,
-- location, and pairing columns of its `current` pairing.
--
-- `_plan_id` is the argument. A bare `plan_id` in the `WHERE` would be
-- the column, and the condition would match every row.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. To
-- change the function, edit this file; do not add a new versioned script.
--
-- The DROP comes first because `CREATE OR REPLACE` cannot rename an
-- argument or change the return type of an existing function.

DROP FUNCTION IF EXISTS planner.get_plan(uuid);

CREATE FUNCTION planner.get_plan(
    _plan_id uuid
)
RETURNS SETOF planner.plans_with_current_pairing
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.plans_with_current_pairing
    WHERE planner.plans_with_current_pairing.plan_id = _plan_id;
$$;
