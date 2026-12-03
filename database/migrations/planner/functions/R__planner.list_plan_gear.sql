-- `planner.list_plan_gear`: return every gear row of one plan, oldest first.
--
-- `PlanGearService` calls this through `DbService.call_sp_many`. Rows with
-- status `removed` are included, because Claude reads them to avoid
-- suggesting an item the person already dropped. The service leaves them out
-- of what the plan screen shows. The order is the order the rows were added,
-- so a list does not reshuffle between reloads.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.list_plan_gear(uuid);

CREATE FUNCTION planner.list_plan_gear(
    _plan_id uuid
)
RETURNS SETOF planner.plan_gear
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.plan_gear
    WHERE planner.plan_gear.plan_id = _plan_id
    ORDER BY planner.plan_gear.created_at, planner.plan_gear.plan_gear_id;
$$;
