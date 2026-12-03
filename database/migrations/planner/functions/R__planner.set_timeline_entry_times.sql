-- `planner.set_timeline_entry_times`: move or resize several blocks, then fit the setup blocks to their shots.
--
-- `TimelineService.set_entry_times` calls this through
-- `DbService.call_sp_many` when the person drags or resizes a block, when a
-- ripple shifts the later shots with it, and when Undo puts the old times back.
-- `_time_changes` is a JSON array of objects with `timeline_entry_id`,
-- `start_minute_of_shoot_day`, and `end_minute_of_shoot_day`. Every requested block is updated in one `UPDATE`,
-- so a ripple is applied completely or not at all: if one new time breaks a
-- check, Postgres rolls the whole statement back and no block moves.
--
-- Only blocks of `_plan_id` are touched, so a block id from another plan changes
-- nothing and is missing from the returned rows. The service compares the
-- returned ids with the requested ones and reports the difference. Only the
-- times are written; no shot or setup column is.
--
-- A setup block is exactly the span of its shots' blocks, so after the update
-- `planner.fit_setup_blocks_to_shot_blocks` sets each setup block to the
-- earliest start and latest end of its shots. A drag that stretches a shot therefore stretches its setup,
-- and a setup moved without its shots goes back to where its shots are. The
-- returned rows are the requested blocks plus the blocks the fit changed, in
-- their final state.
--
-- The function is `plpgsql` because the fit must run after the update and
-- before the final read, and the fit's changed ids are kept in a variable.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.set_timeline_entry_times(uuid, jsonb);

CREATE FUNCTION planner.set_timeline_entry_times(
    _plan_id       uuid,
    _time_changes  jsonb
)
RETURNS SETOF planner.timeline_entry
LANGUAGE plpgsql
AS $$
DECLARE
    fitted_entry_ids  uuid[];
BEGIN
    UPDATE planner.timeline_entry
    SET start_minute_of_shoot_day = requested_change.start_minute_of_shoot_day,
        end_minute_of_shoot_day = requested_change.end_minute_of_shoot_day
    FROM jsonb_to_recordset(_time_changes) AS requested_change (
        timeline_entry_id          uuid,
        start_minute_of_shoot_day  integer,
        end_minute_of_shoot_day    integer
    )
    WHERE planner.timeline_entry.plan_id = _plan_id
      AND planner.timeline_entry.timeline_entry_id = requested_change.timeline_entry_id;

    SELECT COALESCE(array_agg(fitted_entry.timeline_entry_id), ARRAY[]::uuid[])
    INTO fitted_entry_ids
    FROM planner.fit_setup_blocks_to_shot_blocks(_plan_id) AS fitted_entry;

    RETURN QUERY
    SELECT planner.timeline_entry.*
    FROM planner.timeline_entry
    WHERE planner.timeline_entry.plan_id = _plan_id
      AND (
          planner.timeline_entry.timeline_entry_id = ANY(fitted_entry_ids)
          OR planner.timeline_entry.timeline_entry_id IN (
              SELECT requested_change.timeline_entry_id
              FROM jsonb_to_recordset(_time_changes) AS requested_change (timeline_entry_id uuid)
          )
      );
END;
$$;
