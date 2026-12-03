-- `planner.set_current_shoot_schedule_location`: make one pairing the plan's
-- current one.
--
-- The other stored functions that add, discard, or restore a pairing call this
-- to change which row the plan shows. It is never called from Python, so the
-- application cannot flip the flag on its own.
--
-- A plan has one `current` pairing, enforced by
-- `uq_shoot_schedule_location_current_per_plan`. Postgres checks that index
-- after every statement and cannot defer it, so this function demotes the old
-- row in one statement and promotes the new one in the next, in that order. A
-- single `UPDATE` that flipped both would briefly leave two `current` rows.
--
-- It does not touch the schedule blocks in `planner.timeline_entry`. A block
-- that ends up outside a new shoot window stays where it is and the Shoot Day
-- chart flags it, because a window change must never silently move or erase a
-- time the person placed.
--
-- This function returns nothing. The caller reads the plan back from
-- `planner.plans_with_current_pairing` after it has finished its own writes.

DROP FUNCTION IF EXISTS planner.set_current_shoot_schedule_location(uuid, uuid);

CREATE FUNCTION planner.set_current_shoot_schedule_location(
    _plan_id                    uuid,
    _shoot_schedule_location_id uuid
)
RETURNS void
LANGUAGE sql
AS $$
    UPDATE planner.shoot_schedule_location
    SET plan_association = 'previous'
    WHERE planner.shoot_schedule_location.plan_id = _plan_id
      AND planner.shoot_schedule_location.plan_association = 'current'
      AND planner.shoot_schedule_location.shoot_schedule_location_id <> _shoot_schedule_location_id;

    UPDATE planner.shoot_schedule_location
    SET plan_association = 'current'
    WHERE planner.shoot_schedule_location.plan_id = _plan_id
      AND planner.shoot_schedule_location.shoot_schedule_location_id = _shoot_schedule_location_id;
$$;
