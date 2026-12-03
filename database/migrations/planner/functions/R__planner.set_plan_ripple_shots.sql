-- `planner.set_plan_ripple_shots`: store a plan's Ripple shots setting.
--
-- `PlanService.set_plan_ripple_shots` calls this when the user flips the Ripple
-- shots switch on the Shoot Day tab. It writes only `ripple_shots`, so the
-- switch cannot overwrite status or schedule the way `planner.update_plan`
-- could. Zero rows come back when the id is unknown, which the Python side
-- reports as `PlanNotFound`.
--
-- Argument names start with `_` so `_ripple_shots` is the argument and
-- `ripple_shots` is the column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.set_plan_ripple_shots(uuid, boolean);

CREATE FUNCTION planner.set_plan_ripple_shots(
    _plan_id      uuid,
    _ripple_shots boolean
)
RETURNS SETOF planner.plans_with_current_pairing
LANGUAGE sql
AS $$
    UPDATE planner.plan
    SET ripple_shots = _ripple_shots
    WHERE planner.plan.plan_id = _plan_id;

    SELECT *
    FROM planner.plans_with_current_pairing
    WHERE planner.plans_with_current_pairing.plan_id = _plan_id;
$$;
