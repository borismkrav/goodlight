-- `planner.insert_timeline_entry`: add one block to a plan's shoot-day schedule, and return it.
--
-- `TimelineService` calls this through `DbService.call_sp_one` when the person
-- drops a shot or a setup on the chart, adds an activity, or when Claude
-- suggests one. The times are minutes counted from midnight on the plan's shoot
-- date (see `V1.025.000__planner.timeline_entry.sql`). `_shot_id` and
-- `_shot_setup_id` must be rows of the same plan; the service
-- checks that before calling, because a foreign key cannot compare plans. The
-- table's checks reject a block that ends at or before its start, a time off the
-- 5-minute marks, a kind that does not match which id is set, and an unknown
-- kind or status.
--
-- Argument names start with `_` so a name such as `_plan_id` is the
-- argument and `plan_id` is the column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.insert_timeline_entry(
    uuid, time, time, text, text, uuid, text
);
DROP FUNCTION IF EXISTS planner.insert_timeline_entry(
    uuid, uuid, integer, integer, text, text, uuid, uuid, boolean, text
);
DROP FUNCTION IF EXISTS planner.insert_timeline_entry(
    uuid, integer, integer, text, text, uuid, uuid, boolean, text
);

CREATE FUNCTION planner.insert_timeline_entry(
    _plan_id                    uuid,
    _start_minute_of_shoot_day  integer,
    _end_minute_of_shoot_day    integer,
    _title                      text,
    _entry_kind                 text,
    _shot_id                    uuid,
    _shot_setup_id              uuid,
    _is_locked                  boolean,
    _timeline_status            text
)
RETURNS SETOF planner.timeline_entry
LANGUAGE sql
AS $$
    INSERT INTO planner.timeline_entry (
        plan_id,
        start_minute_of_shoot_day,
        end_minute_of_shoot_day,
        title,
        entry_kind,
        shot_id,
        shot_setup_id,
        is_locked,
        timeline_status
    )
    VALUES (
        _plan_id,
        _start_minute_of_shoot_day,
        _end_minute_of_shoot_day,
        _title,
        _entry_kind,
        _shot_id,
        _shot_setup_id,
        _is_locked,
        _timeline_status
    )
    RETURNING *;
$$;
