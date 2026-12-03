-- `planner.count_plan_gear_usage`: count the shots of a plan that plan one kit item.
--
-- `PlanGearService` calls this through `DbService.call_sp_one` before the
-- person removes a kit item, so the confirm dialog can say how many shots will
-- lose the item. A removed shot is not counted, because the Shots tab does not
-- show it. `_plan_id` is part of the match, so a kit row id from another plan
-- counts zero. The function always returns one row.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.count_plan_gear_usage(uuid, uuid);

CREATE FUNCTION planner.count_plan_gear_usage(
    _plan_id       uuid,
    _plan_gear_id  uuid
)
RETURNS TABLE (shot_count integer)
LANGUAGE sql
STABLE
AS $$
    SELECT COUNT(*)::integer
    FROM planner.shot_plan_gear
    JOIN planner.shot
        ON planner.shot.shot_id = planner.shot_plan_gear.shot_id
    WHERE planner.shot.plan_id = _plan_id
      AND planner.shot.shot_status <> 'removed'
      AND planner.shot_plan_gear.plan_gear_id = _plan_gear_id;
$$;
