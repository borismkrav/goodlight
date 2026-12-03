-- `planner.set_plan_photo_display_mode`: store which hero photo a plan shows.
--
-- `PlanService.set_plan_photo_display_mode` calls this when the user flips
-- the city / location toggle on the plan screen. It writes only
-- `photo_display_mode`, so the toggle cannot overwrite status or schedule the
-- way `planner.update_plan` could. Zero rows come back when the id is
-- unknown, which the Python side reports as `PlanNotFound`.
--
-- Argument names start with `_` so `_photo_display_mode` is the argument
-- and `photo_display_mode` is the column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.set_plan_photo_display_mode(uuid, text);

CREATE FUNCTION planner.set_plan_photo_display_mode(
    _plan_id            uuid,
    _photo_display_mode text
)
RETURNS SETOF planner.plans_with_current_pairing
LANGUAGE sql
AS $$
    UPDATE planner.plan
    SET photo_display_mode = _photo_display_mode
    WHERE planner.plan.plan_id = _plan_id;

    SELECT *
    FROM planner.plans_with_current_pairing
    WHERE planner.plans_with_current_pairing.plan_id = _plan_id;
$$;
