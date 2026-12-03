-- `planner.insert_shot_location`: add one location to the end of a plan's list of locations, and return it.
--
-- `ShotService.add_shot_location` calls this through `DbService.call_sp_one`
-- when the person adds a location. The new location takes the next number on
-- the plan (the highest `sequence` plus one, or 1 for the first location), so
-- it never lands between two locations the person already has, and its number
-- on the screen is the next one in line.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.insert_shot_location(uuid, text);

CREATE FUNCTION planner.insert_shot_location(
    _plan_id        uuid,
    _location_name  text
)
RETURNS SETOF planner.shot_location
LANGUAGE sql
AS $$
    INSERT INTO planner.shot_location (
        plan_id,
        sequence,
        location_name
    )
    SELECT
        _plan_id,
        COALESCE(MAX(planner.shot_location.sequence), 0) + 1,
        _location_name
    FROM planner.shot_location
    WHERE planner.shot_location.plan_id = _plan_id
    RETURNING *;
$$;
