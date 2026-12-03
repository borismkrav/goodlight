-- `planner.update_shot_location`: rename one location.
--
-- `ShotService.update_shot_location` calls this through
-- `DbService.call_sp_one_or_none` when the person renames a location.
-- `_plan_id` is part of the match, so a location id that belongs to another plan
-- changes nothing and returns no row, which the service reports as "not on this
-- plan". The location's place on the list is not touched.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.update_shot_location(uuid, uuid, text);

CREATE FUNCTION planner.update_shot_location(
    _plan_id           uuid,
    _shot_location_id  uuid,
    _location_name     text
)
RETURNS SETOF planner.shot_location
LANGUAGE sql
AS $$
    UPDATE planner.shot_location
    SET location_name = _location_name
    WHERE planner.shot_location.plan_id = _plan_id
      AND planner.shot_location.shot_location_id = _shot_location_id
    RETURNING *;
$$;
