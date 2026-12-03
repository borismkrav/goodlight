-- `planner.insert_shot_setup_timeline_entry`: put a whole setup on the shoot day together with a block for each of its shots, and return the setup block.
--
-- `TimelineService.add_timeline_entry` calls this through
-- `DbService.call_sp_one` when the person drops a setup on the chart. Dragging
-- a setup must bring its shots with it, so one call stores the setup block and
-- one 5-minute `shot` block for each accepted shot of the setup, back to back
-- in the order of the shot list, starting at `_start_minute_of_shoot_day`. The setup block then covers exactly those
-- blocks, so it is as long as 5 minutes times the number of shots. Doing it in
-- one function means a drop is stored completely or not at all.
--
-- The setup block is first inserted one minute long when the setup has shots,
-- and `planner.sync_setup_blocks_with_shots` lays the shot blocks out from its
-- start and then fits the setup block to them. A shot of the setup that
-- already has a block of its own (it was scheduled alone before) keeps that
-- row: the same function moves it into its place in the sequence. A setup with no accepted shot has nothing to lay out, so its block
-- keeps the end given in `_end_minute_of_shoot_day`.
--
-- `_shot_setup_id` must be a row of the same plan; the service checks that
-- before calling, because a foreign key cannot compare plans. The service also checks that the sequence fits before the end of the
-- schedule.
--
-- The function is `plpgsql` because it runs the insert and then the sync in
-- order, and reads the setup block back after the sync changed it.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.insert_shot_setup_timeline_entry(uuid, uuid, uuid, integer, integer, boolean);
DROP FUNCTION IF EXISTS planner.insert_shot_setup_timeline_entry(uuid, uuid, integer, integer, boolean);

CREATE FUNCTION planner.insert_shot_setup_timeline_entry(
    _plan_id                    uuid,
    _shot_setup_id              uuid,
    _start_minute_of_shoot_day  integer,
    _end_minute_of_shoot_day    integer,
    _is_locked                  boolean
)
RETURNS SETOF planner.timeline_entry
LANGUAGE plpgsql
AS $$
DECLARE
    setup_block_id  uuid;
    has_shots       boolean;
BEGIN
    SELECT EXISTS (
        SELECT 1
        FROM planner.shot
        WHERE planner.shot.plan_id = _plan_id
          AND planner.shot.shot_setup_id = _shot_setup_id
          AND planner.shot.shot_status = 'accepted'
    )
    INTO has_shots;

    INSERT INTO planner.timeline_entry (
        plan_id,
        start_minute_of_shoot_day,
        end_minute_of_shoot_day,
        entry_kind,
        shot_setup_id,
        is_locked,
        timeline_status
    )
    VALUES (
        _plan_id,
        _start_minute_of_shoot_day,
        CASE WHEN has_shots THEN _start_minute_of_shoot_day + 1 ELSE _end_minute_of_shoot_day END,
        'shot_setup',
        _shot_setup_id,
        _is_locked,
        'accepted'
    )
    RETURNING planner.timeline_entry.timeline_entry_id INTO setup_block_id;

    PERFORM planner.sync_setup_blocks_with_shots(_plan_id);

    RETURN QUERY
    SELECT planner.timeline_entry.*
    FROM planner.timeline_entry
    WHERE planner.timeline_entry.timeline_entry_id = setup_block_id;
END;
$$;
