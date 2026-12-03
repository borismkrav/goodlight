-- `planner.update_timeline_entry`: replace the times, title, kind, and lock of one block.
--
-- `TimelineService` calls this through `DbService.call_sp_one_or_none` when
-- the person saves an edit in the block form. All fields are written, so the
-- service merges the person's change with the stored row first and passes the
-- complete result. The shot or setup a block points at is not an argument: a
-- block never changes which creative item it stands for, so moving a block to
-- another time cannot reassign a shot's setup. `_plan_id` is part of
-- the match, so a block id that belongs to another plan changes nothing and
-- returns no row, which the service reports as "not on this plan". The status
-- has its own function.
--
-- A setup block is exactly the span of its shots' blocks, so after the update
-- `planner.fit_setup_blocks_to_shot_blocks` sets every setup block back to the
-- span of its shots, and the returned row is the block as it is after that fit.
-- Editing the times of a shot block therefore resizes its setup block. The
-- function is `plpgsql` because the fit runs between the update and the read.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.update_timeline_entry(
    uuid, uuid, time, time, text, text, uuid
);
DROP FUNCTION IF EXISTS planner.update_timeline_entry(
    uuid, uuid, uuid, integer, integer, text, text, boolean
);
DROP FUNCTION IF EXISTS planner.update_timeline_entry(
    uuid, uuid, integer, integer, text, text, boolean
);

CREATE FUNCTION planner.update_timeline_entry(
    _plan_id                    uuid,
    _timeline_entry_id          uuid,
    _start_minute_of_shoot_day  integer,
    _end_minute_of_shoot_day    integer,
    _title                      text,
    _entry_kind                 text,
    _is_locked                  boolean
)
RETURNS SETOF planner.timeline_entry
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE planner.timeline_entry
    SET start_minute_of_shoot_day = _start_minute_of_shoot_day,
        end_minute_of_shoot_day = _end_minute_of_shoot_day,
        title = _title,
        entry_kind = _entry_kind,
        is_locked = _is_locked
    WHERE planner.timeline_entry.plan_id = _plan_id
      AND planner.timeline_entry.timeline_entry_id = _timeline_entry_id;

    PERFORM planner.fit_setup_blocks_to_shot_blocks(_plan_id);

    RETURN QUERY
    SELECT planner.timeline_entry.*
    FROM planner.timeline_entry
    WHERE planner.timeline_entry.plan_id = _plan_id
      AND planner.timeline_entry.timeline_entry_id = _timeline_entry_id;
END;
$$;
