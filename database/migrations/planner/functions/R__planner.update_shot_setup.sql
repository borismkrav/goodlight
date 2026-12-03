-- `planner.update_shot_setup`: replace the name and the location of one setup.
--
-- `ShotService.update_shot_setup` calls this through
-- `DbService.call_sp_one_or_none` when the person saves the setup form. Both
-- fields are written, so the service merges the person's change with the
-- stored row first and passes the complete result. `_plan_id` is part of the
-- match, so a setup id that belongs to another plan changes nothing and
-- returns no row, which the service reports as "not on this plan". The setup's
-- place on the list is not touched: `planner.arrange_shots` owns it.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.update_shot_setup(uuid, uuid, text, text);
DROP FUNCTION IF EXISTS planner.update_shot_setup(uuid, uuid, text, uuid);

CREATE FUNCTION planner.update_shot_setup(
    _plan_id           uuid,
    _shot_setup_id     uuid,
    _setup_name        text,
    _shot_location_id  uuid
)
RETURNS SETOF planner.shot_setup
LANGUAGE sql
AS $$
    UPDATE planner.shot_setup
    SET setup_name = _setup_name,
        shot_location_id = _shot_location_id
    WHERE planner.shot_setup.plan_id = _plan_id
      AND planner.shot_setup.shot_setup_id = _shot_setup_id
    RETURNING *;
$$;
