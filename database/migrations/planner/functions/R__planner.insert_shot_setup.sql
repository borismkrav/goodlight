-- `planner.insert_shot_setup`: add one setup to the end of a plan's list of setups, and return it.
--
-- `ShotService.add_shot_setup` calls this through `DbService.call_sp_one` when
-- the person adds a setup. The new setup takes the next number on the plan
-- (the highest `sequence` plus one, or 1 for the first setup), so it never
-- lands between two setups the person already ordered, and it is the last
-- setup of its location. `_shot_location_id` is the location the setup goes
-- under, or null for no location; the service has already checked that the
-- location is on the same plan.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.insert_shot_setup(uuid, text, text);
DROP FUNCTION IF EXISTS planner.insert_shot_setup(uuid, text, uuid);

CREATE FUNCTION planner.insert_shot_setup(
    _plan_id           uuid,
    _setup_name        text,
    _shot_location_id  uuid
)
RETURNS SETOF planner.shot_setup
LANGUAGE sql
AS $$
    INSERT INTO planner.shot_setup (
        plan_id,
        sequence,
        setup_name,
        shot_location_id
    )
    SELECT
        _plan_id,
        COALESCE(MAX(planner.shot_setup.sequence), 0) + 1,
        _setup_name,
        _shot_location_id
    FROM planner.shot_setup
    WHERE planner.shot_setup.plan_id = _plan_id
    RETURNING *;
$$;
