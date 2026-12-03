-- `planner.list_timeline_entries`: return every block of one plan's schedule, earliest first.
--
-- `TimelineService` calls this through `DbService.call_sp_many`. Rows with
-- status `removed` are included, because Claude reads them to avoid suggesting
-- a block the person already dropped. The service leaves them out of what the
-- Shoot Day chart shows. The order is clock order (start, then end), so a list
-- does not reshuffle between reloads; blocks that start together keep the order
-- they were added in. The chart row a block is drawn in is not stored here: it is
-- worked out from the block's setup location when the block is displayed.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.list_timeline_entries(uuid);

CREATE FUNCTION planner.list_timeline_entries(
    _plan_id uuid
)
RETURNS SETOF planner.timeline_entry
LANGUAGE sql
STABLE
AS $$
    SELECT planner.timeline_entry.*
    FROM planner.timeline_entry
    WHERE planner.timeline_entry.plan_id = _plan_id
    ORDER BY planner.timeline_entry.start_minute_of_shoot_day,
             planner.timeline_entry.end_minute_of_shoot_day,
             planner.timeline_entry.created_at,
             planner.timeline_entry.timeline_entry_id;
$$;
