-- `planner.set_shot_status`: accept, remove, or re-suggest one shot of a plan.
--
-- `ShotService` calls this through `DbService.call_sp_one_or_none` when the
-- person presses Accept, Dismiss, or Remove on a shot. `_plan_id` is part of
-- the match, so a shot id that belongs to another plan changes nothing and
-- returns no row, which the service reports as "not on this plan".
--
-- When the new status is `removed`, the shot's blocks on the shoot day are
-- marked `removed` in the same function. A shot that is off the shot list must
-- not keep a time on the schedule. The blocks are kept as `removed` rows, not
-- deleted, like every other removed schedule block. Any other status leaves the
-- blocks as they are, so re-suggesting or accepting a shot never moves them.
--
-- A setup block on the shoot day is exactly the span of its shots' blocks, so
-- the function ends with `planner.sync_setup_blocks_with_shots`: a removed
-- shot's setup block shrinks, and an accepted shot of a setup that is on the
-- shoot day gets a 5-minute block at the end of that setup block.
--
-- The updates run first and the shot is then read from the view `planner.shots`,
-- so the returned row carries `plan_gear_ids` and the new status. A single
-- statement cannot do both, because a view read in the same statement as the
-- update still sees the old row. The function is `plpgsql` because it runs the
-- steps in order and calls a function that Flyway creates after this one
-- (repeatable scripts run in alphabetical order).
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.set_shot_status(uuid, uuid, text);

CREATE FUNCTION planner.set_shot_status(
    _plan_id      uuid,
    _shot_id      uuid,
    _shot_status  text
)
RETURNS SETOF planner.shots
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE planner.shot
    SET shot_status = _shot_status
    WHERE planner.shot.plan_id = _plan_id
      AND planner.shot.shot_id = _shot_id;

    UPDATE planner.timeline_entry
    SET timeline_status = 'removed'
    WHERE _shot_status = 'removed'
      AND planner.timeline_entry.plan_id = _plan_id
      AND planner.timeline_entry.shot_id = _shot_id;

    PERFORM planner.sync_setup_blocks_with_shots(_plan_id);

    RETURN QUERY
    SELECT planner.shots.*
    FROM planner.shots
    WHERE planner.shots.plan_id = _plan_id
      AND planner.shots.shot_id = _shot_id;
END;
$$;
