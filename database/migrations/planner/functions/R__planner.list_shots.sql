-- `planner.list_shots`: return every shot of one plan in display order.
--
-- `ShotService` calls this through `DbService.call_sp_many`. It reads the view
-- `planner.shots`, so each shot comes with its kit items (`plan_gear_ids`). Rows with status
-- `removed` are included, because Claude reads them to avoid suggesting a shot
-- the person already dropped. The service leaves them out of what the Shots
-- tab shows. The order is the order the tab numbers the shots in: first by the
-- setup's place on the list, with unassigned shots last, then by the shot's
-- place inside its setup, with the time the row was added and its id to break
-- a tie, so a list does not reshuffle between reloads.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.list_shots(uuid);

CREATE FUNCTION planner.list_shots(
    _plan_id uuid
)
RETURNS SETOF planner.shots
LANGUAGE sql
STABLE
AS $$
    SELECT planner.shots.*
    FROM planner.shots
    LEFT JOIN planner.shot_setup
        ON planner.shot_setup.shot_setup_id = planner.shots.shot_setup_id
    LEFT JOIN planner.shot_location
        ON planner.shot_location.shot_location_id = planner.shot_setup.shot_location_id
    WHERE planner.shots.plan_id = _plan_id
    ORDER BY
        (planner.shot_setup.shot_setup_id IS NULL),
        planner.shot_location.sequence NULLS LAST,
        planner.shot_location.created_at NULLS LAST,
        planner.shot_location.shot_location_id NULLS LAST,
        planner.shot_setup.sequence,
        planner.shots.sequence,
        planner.shots.created_at,
        planner.shots.shot_id;
$$;
