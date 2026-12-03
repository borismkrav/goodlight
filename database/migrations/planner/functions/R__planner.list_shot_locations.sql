-- `planner.list_shot_locations`: return every location of one plan in list order.
--
-- `ShotService` calls this through `DbService.call_sp_many`. The order is the
-- list order (`sequence`), with the time the row was added and its id to break
-- a tie, so "Location 01" and "Location 02" do not reshuffle between reloads.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.list_shot_locations(uuid);

CREATE FUNCTION planner.list_shot_locations(
    _plan_id uuid
)
RETURNS SETOF planner.shot_location
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.shot_location
    WHERE planner.shot_location.plan_id = _plan_id
    ORDER BY
        planner.shot_location.sequence,
        planner.shot_location.created_at,
        planner.shot_location.shot_location_id;
$$;
