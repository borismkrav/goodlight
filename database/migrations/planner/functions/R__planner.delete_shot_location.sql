-- `planner.delete_shot_location`: delete one location and keep its setups as setups with no location.
--
-- `ShotService.delete_shot_location` calls this through
-- `DbService.call_sp_one_or_none`. The person deleted the place, not the
-- arrangements and shots they planned, so the location's setups stay on the
-- list with no location, and their shots stay in them. The same statement
-- clears the setups and deletes the location, so a location is never gone while
-- a setup still points at it. `_plan_id` is part of the match, so a location id
-- that belongs to another plan deletes nothing and returns no row. The deleted
-- row is returned.
--
-- `fk_shot_setup_shot_location` would also clear the setups' location when the
-- row is deleted. This function does it explicitly so the behavior is visible
-- here and does not depend on the rule alone.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.delete_shot_location(uuid, uuid);

CREATE FUNCTION planner.delete_shot_location(
    _plan_id           uuid,
    _shot_location_id  uuid
)
RETURNS SETOF planner.shot_location
LANGUAGE sql
AS $$
    WITH unlocated_setups AS (
        UPDATE planner.shot_setup
        SET shot_location_id = NULL
        WHERE planner.shot_setup.plan_id = _plan_id
          AND planner.shot_setup.shot_location_id = _shot_location_id
        RETURNING planner.shot_setup.shot_setup_id
    )
    DELETE FROM planner.shot_location
    WHERE planner.shot_location.plan_id = _plan_id
      AND planner.shot_location.shot_location_id = _shot_location_id
    RETURNING *;
$$;
