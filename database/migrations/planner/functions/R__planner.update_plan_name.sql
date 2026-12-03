-- `planner.update_plan_name`: replace the title of one plan and return the row.
--
-- `PlanService.update_plan_name` calls this when the plans screen edits
-- `plan_name` on its own. `planner.update_plan`
-- also writes status, schedule, and the plan, so a title edit must not call it.
-- `plan_id` stays the key. Every other column stays as it was. Zero rows
-- come back when the id is unknown, which the Python side reports as
-- `PlanNotFound`.
--
-- Argument names start with `_` so `_plan_name` is the argument and
-- `plan_name` is the column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. To
-- change the function, edit this file; do not add a new versioned script.
--
-- The DROP line comes first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS planner.update_plan_name(uuid, text);

CREATE FUNCTION planner.update_plan_name(
    _plan_id   uuid,
    _plan_name text
)
RETURNS SETOF planner.plans_with_current_pairing
LANGUAGE sql
AS $$
    UPDATE planner.plan
    SET plan_name = _plan_name
    WHERE planner.plan.plan_id = _plan_id;

    SELECT *
    FROM planner.plans_with_current_pairing
    WHERE planner.plans_with_current_pairing.plan_id = _plan_id;
$$;
