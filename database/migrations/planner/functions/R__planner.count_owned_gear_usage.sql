-- `planner.count_owned_gear_usage`: count the plans and shots that use one item of a person's gear.
--
-- `GearService` calls this through `DbService.call_sp_one` before the person
-- archives an item, so the confirm dialog can say how many plan kits and shots
-- will lose it (see `planner.set_person_gear_archived`, which does the removal).
-- It counts the person's plans that have the item on their kit list as an
-- `owned` row that is not removed, and the shots of those plans that plan that
-- row. A removed shot is not counted, because the Shots tab does not show it.
-- The function always returns one row, with zeros when nothing uses the item.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.count_owned_gear_usage(uuid, uuid);

CREATE FUNCTION planner.count_owned_gear_usage(
    _person_id  uuid,
    _item_id    uuid
)
RETURNS TABLE (plan_count integer, shot_count integer)
LANGUAGE sql
STABLE
AS $$
    SELECT
        COUNT(DISTINCT planner.plan_gear.plan_id)::integer,
        COUNT(DISTINCT planner.shot.shot_id)::integer
    FROM planner.plan_gear
    JOIN planner.plan
        ON planner.plan.plan_id = planner.plan_gear.plan_id
    LEFT JOIN planner.shot_plan_gear
        ON planner.shot_plan_gear.plan_gear_id = planner.plan_gear.plan_gear_id
    LEFT JOIN planner.shot
        ON planner.shot.shot_id = planner.shot_plan_gear.shot_id
       AND planner.shot.shot_status <> 'removed'
    WHERE planner.plan.person_id = _person_id
      AND planner.plan_gear.item_id = _item_id
      AND planner.plan_gear.gear_source = 'owned'
      AND planner.plan_gear.plan_gear_status <> 'removed';
$$;
