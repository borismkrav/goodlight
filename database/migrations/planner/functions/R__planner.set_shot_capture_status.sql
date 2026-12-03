-- `planner.set_shot_capture_status`: set how far a shot has got on the shoot day.
--
-- `ShotService` calls this through `DbService.call_sp_one_or_none` when the
-- person picks Planned, Captured, or Skipped on a shot's status
-- chip. `_plan_id` is part of the match, so a shot id that belongs to another
-- plan changes nothing and returns no row. `captured_at` is set to the current
-- time when the status becomes `captured` and cleared for any other status, so
-- the shot records when it was actually taken. The shot's blocks in
-- `planner.timeline_entry` are not touched, so marking a shot captured never
-- overwrites its planned times. The update runs first and the shot is then read
-- from the view `planner.shots`, so the returned row carries `plan_gear_ids`
-- and the new status.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.set_shot_capture_status(uuid, uuid, text);

CREATE FUNCTION planner.set_shot_capture_status(
    _plan_id         uuid,
    _shot_id         uuid,
    _capture_status  text
)
RETURNS SETOF planner.shots
LANGUAGE sql
AS $$
    UPDATE planner.shot
    SET capture_status = _capture_status,
        captured_at = CASE WHEN _capture_status = 'captured' THEN now() ELSE NULL END
    WHERE planner.shot.plan_id = _plan_id
      AND planner.shot.shot_id = _shot_id;

    SELECT planner.shots.*
    FROM planner.shots
    WHERE planner.shots.plan_id = _plan_id
      AND planner.shots.shot_id = _shot_id;
$$;
