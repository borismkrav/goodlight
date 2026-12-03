-- `planner.set_plan_gear_status`: accept, remove, or re-suggest one gear row of a plan.
--
-- `PlanGearService` calls this through `DbService.call_sp_one_or_none` when the
-- person presses Accept, Dismiss, or Remove on an item. `_plan_id` is part of
-- the match, so a row id that belongs to another plan changes nothing and
-- returns no row, which the service reports as "not on this plan". The updated
-- row is returned so the screen can redraw it from the reply.
--
-- A row that becomes `removed` (a dismissed suggestion or a removed item) stays
-- stored, so Claude does not suggest the item again. The trigger
-- `tr_plan_gear_delete_shot_plan_gear_on_remove`
-- (`R__planner.delete_shot_plan_gear_of_removed_plan_gear.sql`) then deletes the
-- item's rows in `planner.shot_plan_gear`, so the item is taken off every shot
-- that planned it. Accepting or re-suggesting a row leaves the shots alone.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.set_plan_gear_status(uuid, uuid, text);

CREATE FUNCTION planner.set_plan_gear_status(
    _plan_id           uuid,
    _plan_gear_id      uuid,
    _plan_gear_status  text
)
RETURNS SETOF planner.plan_gear
LANGUAGE sql
AS $$
    UPDATE planner.plan_gear
    SET plan_gear_status = _plan_gear_status
    WHERE planner.plan_gear.plan_id = _plan_id
      AND planner.plan_gear.plan_gear_id = _plan_gear_id
    RETURNING *;
$$;
