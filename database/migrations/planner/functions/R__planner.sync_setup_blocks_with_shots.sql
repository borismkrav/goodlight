-- `planner.sync_setup_blocks_with_shots`: give every shot of a scheduled setup its block, then fit the setup blocks.
--
-- A setup block on the shoot day is exactly the span of its shots' blocks (see
-- `planner.fit_setup_blocks_to_shot_blocks`), so every accepted shot of a
-- setup that is on the shoot day must have a block inside that setup block.
-- The shot list can break this at any time: the person adds a shot to the
-- setup, duplicates one, drags a shot in from another setup, or accepts a
-- shot Claude suggested. The stored functions that change the shot list call
-- this function afterwards, and so does `planner.set_timeline_entry_status` when
-- a setup block is accepted or restored, and `planner.insert_shot_setup_timeline_entry`
-- when a setup is dropped on the chart. One function holds the rule, so none of
-- those callers repeats it.
--
-- For every setup block of `_plan_id` with status `accepted`, and every
-- `accepted` shot of that setup, the shot is one of three things:
--
-- - Placed: it has a block that is not `removed`, inside the setup block's
--   times. Nothing is done.
-- - Missing: it has no block that is not `removed`. A new `accepted` block of
--   5 minutes is inserted.
-- - Stray: it has such a block, but the block is outside the setup block's
--   times. That happens when the shot was dragged here from another setup. The
--   block is not duplicated (a shot has one block, see
--   `uq_timeline_entry_active_shot`): its row is moved to the times below.
--
-- Missing and stray shots are put one after another, 5 minutes each, starting
-- where the placed shots end (or at the start of the setup block when no shot
-- is placed), in the order of the shot list (`sequence`, then the time the
-- shot was created). A block that would end after minute 2880, the end of the
-- schedule, is left out, because a check refuses it and the shot list change
-- must not fail for a schedule that is full.
--
-- The last step calls `planner.fit_setup_blocks_to_shot_blocks`, so each setup
-- block grows to cover its new blocks and shrinks when a shot left it.
--
-- The function is `plpgsql` and returns nothing. Callers run it with `PERFORM`
-- after they write their own rows, because it must see those rows.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.sync_setup_blocks_with_shots(uuid);

CREATE FUNCTION planner.sync_setup_blocks_with_shots(
    _plan_id uuid
)
RETURNS void
LANGUAGE plpgsql
AS $$
BEGIN
    WITH setup_shots AS (
        SELECT
            setup_block.timeline_entry_id AS setup_entry_id,
            setup_block.start_minute_of_shoot_day AS setup_start_minute,
            planner.shot.shot_id,
            planner.shot.sequence AS shot_sequence,
            planner.shot.created_at AS shot_created_at,
            shot_block.timeline_entry_id AS shot_block_id,
            shot_block.end_minute_of_shoot_day AS shot_block_end_minute,
            COALESCE(
                shot_block.start_minute_of_shoot_day >= setup_block.start_minute_of_shoot_day
                AND shot_block.end_minute_of_shoot_day <= setup_block.end_minute_of_shoot_day,
                FALSE
            ) AS is_placed
        FROM planner.timeline_entry AS setup_block
        JOIN planner.shot
            ON planner.shot.shot_setup_id = setup_block.shot_setup_id
        LEFT JOIN planner.timeline_entry AS shot_block
            ON shot_block.shot_id = planner.shot.shot_id
           AND shot_block.timeline_status <> 'removed'
        WHERE setup_block.plan_id = _plan_id
          AND setup_block.entry_kind = 'shot_setup'
          AND setup_block.timeline_status = 'accepted'
          AND planner.shot.plan_id = _plan_id
          AND planner.shot.shot_status = 'accepted'
    ),
    setup_tails AS (
        SELECT
            setup_shots.setup_entry_id,
            COALESCE(
                MAX(setup_shots.shot_block_end_minute) FILTER (WHERE setup_shots.is_placed),
                MIN(setup_shots.setup_start_minute)
            ) AS tail_minute
        FROM setup_shots
        GROUP BY setup_shots.setup_entry_id
    ),
    shots_to_place AS (
        SELECT
            setup_shots.shot_id,
            setup_shots.shot_block_id,
            setup_tails.tail_minute
                + 5 * (
                    ROW_NUMBER() OVER (
                        PARTITION BY setup_shots.setup_entry_id
                        ORDER BY
                            setup_shots.shot_sequence,
                            setup_shots.shot_created_at,
                            setup_shots.shot_id
                    ) - 1
                ) AS new_start_minute
        FROM setup_shots
        JOIN setup_tails
            ON setup_tails.setup_entry_id = setup_shots.setup_entry_id
        WHERE NOT setup_shots.is_placed
    ),
    moved_stray_blocks AS (
        UPDATE planner.timeline_entry
        SET start_minute_of_shoot_day = shots_to_place.new_start_minute,
            end_minute_of_shoot_day = shots_to_place.new_start_minute + 5
        FROM shots_to_place
        WHERE planner.timeline_entry.timeline_entry_id = shots_to_place.shot_block_id
          AND shots_to_place.new_start_minute + 5 <= 2880
        RETURNING planner.timeline_entry.timeline_entry_id
    )
    INSERT INTO planner.timeline_entry (
        plan_id,
        start_minute_of_shoot_day,
        end_minute_of_shoot_day,
        entry_kind,
        shot_id,
        timeline_status
    )
    SELECT
        _plan_id,
        shots_to_place.new_start_minute,
        shots_to_place.new_start_minute + 5,
        'shot',
        shots_to_place.shot_id,
        'accepted'
    FROM shots_to_place
    WHERE shots_to_place.shot_block_id IS NULL
      AND shots_to_place.new_start_minute + 5 <= 2880;

    PERFORM planner.fit_setup_blocks_to_shot_blocks(_plan_id);
END;
$$;
