-- `planner.list_shot_setups`: return every setup of one plan in display order.
--
-- `ShotService` calls this through `DbService.call_sp_many`. The Shots tab shows
-- the setups location by location, in the order of the locations, with the
-- setups that have no location last. Inside one location the order is the
-- list order (`sequence`), with the time the row was added and its id to break
-- a tie. Returning them in that order means the letters ("A", "B") are the same
-- on every reload and match what the person sees from the top of the page.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.list_shot_setups(uuid);

CREATE FUNCTION planner.list_shot_setups(
    _plan_id uuid
)
RETURNS SETOF planner.shot_setup
LANGUAGE sql
STABLE
AS $$
    SELECT planner.shot_setup.*
    FROM planner.shot_setup
    LEFT JOIN planner.shot_location
        ON planner.shot_location.shot_location_id = planner.shot_setup.shot_location_id
    WHERE planner.shot_setup.plan_id = _plan_id
    ORDER BY
        planner.shot_location.sequence NULLS LAST,
        planner.shot_location.created_at NULLS LAST,
        planner.shot_location.shot_location_id NULLS LAST,
        planner.shot_setup.sequence,
        planner.shot_setup.created_at,
        planner.shot_setup.shot_setup_id;
$$;
