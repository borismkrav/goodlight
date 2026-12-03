-- `planner.fit_setup_blocks_to_shot_blocks`: make every setup block exactly as long as the shot blocks it holds.
--
-- A setup block on the shoot day is not timed on its own. Its start is the
-- earliest start of its shots' blocks and its end is the latest end, so the
-- setup grows when the person drags a shot out, shrinks when a shot is made
-- shorter, and is never longer or shorter than the work inside it. This
-- function applies that rule to every setup block of `_plan_id` and returns the
-- rows it changed. `planner.set_timeline_entry_times` calls it after a drag or
-- an Undo, and `planner.sync_setup_blocks_with_shots` calls it after the shot
-- list changes.
--
-- A shot block belongs to a setup block when its shot's `shot_setup_id` is the
-- setup of an `accepted` setup block of the plan. That is a rule about the
-- creative data, not about where the block sits. Every setup block that has at
-- least one shot block that is not `removed` takes the earliest start and the
-- latest end of those blocks. A setup block with no shot block keeps the times
-- it has, so an empty setup is still a block the person can see and place.
--
-- Only rows whose times would change are updated, so the returned rows are
-- exactly the blocks that moved.
--
-- The function is `LANGUAGE sql` because it is one statement. It never creates a
-- block: `planner.sync_setup_blocks_with_shots` does that.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.fit_setup_blocks_to_shot_blocks(uuid);

CREATE FUNCTION planner.fit_setup_blocks_to_shot_blocks(
    _plan_id uuid
)
RETURNS SETOF planner.timeline_entry
LANGUAGE sql
AS $$
    WITH shot_block_spans AS (
        SELECT
            setup_block.timeline_entry_id AS setup_entry_id,
            MIN(shot_block.start_minute_of_shoot_day) AS first_start_minute,
            MAX(shot_block.end_minute_of_shoot_day) AS last_end_minute
        FROM planner.timeline_entry AS setup_block
        JOIN planner.shot
            ON planner.shot.shot_setup_id = setup_block.shot_setup_id
        JOIN planner.timeline_entry AS shot_block
            ON shot_block.shot_id = planner.shot.shot_id
        WHERE setup_block.plan_id = _plan_id
          AND setup_block.entry_kind = 'shot_setup'
          AND setup_block.timeline_status = 'accepted'
          AND shot_block.plan_id = _plan_id
          AND shot_block.entry_kind = 'shot'
          AND shot_block.timeline_status <> 'removed'
        GROUP BY setup_block.timeline_entry_id
    ),
    fitted_setup_blocks AS (
        UPDATE planner.timeline_entry AS setup_block
        SET start_minute_of_shoot_day = shot_block_spans.first_start_minute,
            end_minute_of_shoot_day = shot_block_spans.last_end_minute
        FROM shot_block_spans
        WHERE setup_block.timeline_entry_id = shot_block_spans.setup_entry_id
          AND (
              setup_block.start_minute_of_shoot_day <> shot_block_spans.first_start_minute
              OR setup_block.end_minute_of_shoot_day <> shot_block_spans.last_end_minute
          )
        RETURNING setup_block.*
    )
    SELECT fitted_setup_blocks.* FROM fitted_setup_blocks;
$$;
