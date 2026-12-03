-- `planner.set_timeline_entry_status`: accept, remove, or re-suggest one block of a plan.
--
-- `TimelineService` calls this through `DbService.call_sp_one_or_none` when
-- the person presses Accept, Dismiss, or Remove on a block, or Undo. `_plan_id`
-- is part of the match, so a block id that belongs to another plan changes
-- nothing and returns no row, which the service reports as "not on this plan".
--
-- A setup block and its shots' blocks are one unit on the shoot day, so a
-- change of the setup block's status carries its shots along:
--
-- - Removing a setup block also marks the blocks of its shots `removed`, so the
--   shots go back to the unscheduled list together with their setup. Their
--   times are kept on the removed rows.
-- - Bringing a setup block back (accepting it, or Undo) first restores the
--   removed block of each accepted shot of the setup that has no block now and
--   whose removed block still lies inside the setup block's times, so Undo
--   puts every shot back exactly where it was. Then
--   `planner.sync_setup_blocks_with_shots` gives the remaining shots a 5-minute
--   block at the end and fits the setup block to all of them. A setup block
--   accepted from `suggested` has no removed shot blocks to restore, so its
--   shots are laid out from its start.
--
-- Every status change ends with the same sync, so accepting a block of a shot
-- whose setup is on the shoot day also puts that block inside its setup block.
--
-- The function is `plpgsql` because the steps must run in order and the block
-- is read back after the sync fitted it.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.set_timeline_entry_status(uuid, uuid, text);

CREATE FUNCTION planner.set_timeline_entry_status(
    _plan_id            uuid,
    _timeline_entry_id  uuid,
    _timeline_status    text
)
RETURNS SETOF planner.timeline_entry
LANGUAGE plpgsql
AS $$
DECLARE
    changed_entry  planner.timeline_entry;
BEGIN
    SELECT *
    INTO changed_entry
    FROM planner.timeline_entry
    WHERE planner.timeline_entry.plan_id = _plan_id
      AND planner.timeline_entry.timeline_entry_id = _timeline_entry_id;

    IF NOT FOUND THEN
        RETURN;
    END IF;

    IF changed_entry.entry_kind = 'shot_setup' AND _timeline_status = 'removed' THEN
        UPDATE planner.timeline_entry
        SET timeline_status = 'removed'
        FROM planner.shot
        WHERE planner.timeline_entry.plan_id = _plan_id
          AND planner.timeline_entry.entry_kind = 'shot'
          AND planner.timeline_entry.shot_id = planner.shot.shot_id
          AND planner.shot.shot_setup_id = changed_entry.shot_setup_id
          AND planner.timeline_entry.timeline_status <> 'removed';
    END IF;

    IF changed_entry.entry_kind = 'shot_setup'
        AND _timeline_status <> 'removed'
        AND changed_entry.timeline_status = 'removed'
    THEN
        UPDATE planner.timeline_entry
        SET timeline_status = 'accepted'
        WHERE planner.timeline_entry.timeline_entry_id IN (
            SELECT DISTINCT ON (removed_block.shot_id) removed_block.timeline_entry_id
            FROM planner.timeline_entry AS removed_block
            JOIN planner.shot
                ON planner.shot.shot_id = removed_block.shot_id
            WHERE removed_block.plan_id = _plan_id
              AND removed_block.entry_kind = 'shot'
              AND removed_block.timeline_status = 'removed'
              AND removed_block.start_minute_of_shoot_day >= changed_entry.start_minute_of_shoot_day
              AND removed_block.end_minute_of_shoot_day <= changed_entry.end_minute_of_shoot_day
              AND planner.shot.shot_setup_id = changed_entry.shot_setup_id
              AND planner.shot.shot_status = 'accepted'
              AND NOT EXISTS (
                  SELECT 1
                  FROM planner.timeline_entry AS active_block
                  WHERE active_block.shot_id = removed_block.shot_id
                    AND active_block.timeline_status <> 'removed'
              )
            ORDER BY removed_block.shot_id, removed_block.created_at DESC, removed_block.timeline_entry_id
        );
    END IF;

    UPDATE planner.timeline_entry
    SET timeline_status = _timeline_status
    WHERE planner.timeline_entry.timeline_entry_id = _timeline_entry_id;

    PERFORM planner.sync_setup_blocks_with_shots(_plan_id);

    RETURN QUERY
    SELECT planner.timeline_entry.*
    FROM planner.timeline_entry
    WHERE planner.timeline_entry.timeline_entry_id = _timeline_entry_id;
END;
$$;
