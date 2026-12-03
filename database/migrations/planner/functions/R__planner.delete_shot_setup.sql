-- `planner.delete_shot_setup`: delete one setup and keep its shots as unassigned shots.
--
-- `ShotService.delete_shot_setup` calls this through
-- `DbService.call_sp_one_or_none`. The person deleted the arrangement, not the
-- pictures they planned, so the setup's shots stay on the list with no setup.
-- They are numbered after the plan's other unassigned shots, in the order they
-- had, so they do not mix in with shots that were already unassigned. The
-- same statement deletes the setup, so a setup is never gone while its shots
-- still point at it. `_plan_id` is part of the match, so a setup id that
-- belongs to another plan deletes nothing and returns no row. The deleted row
-- is returned.
--
-- A setup that is on the shoot day takes its shots' blocks with it: the blocks
-- of its shots are marked `removed` first, so the unassigned shots go back to
-- the unscheduled list, and deleting the setup deletes its own block
-- (`fk_timeline_entry_shot_setup` cascades). Without this the shots would keep
-- blocks that look like they still belong to a setup that is gone.
--
-- `fk_shot_shot_setup` would also clear the shots' setup when the row is
-- deleted. This function does the move itself because that rule cannot
-- renumber the shots. The function is `plpgsql` because it runs the unscheduling
-- first and the delete after.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.delete_shot_setup(uuid, uuid);

CREATE FUNCTION planner.delete_shot_setup(
    _plan_id        uuid,
    _shot_setup_id  uuid
)
RETURNS SETOF planner.shot_setup
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE planner.timeline_entry
    SET timeline_status = 'removed'
    FROM planner.shot
    WHERE planner.timeline_entry.plan_id = _plan_id
      AND planner.timeline_entry.entry_kind = 'shot'
      AND planner.timeline_entry.shot_id = planner.shot.shot_id
      AND planner.shot.shot_setup_id = _shot_setup_id
      AND planner.timeline_entry.timeline_status <> 'removed';

    RETURN QUERY
    WITH highest_unassigned_sequence AS (
        SELECT COALESCE(MAX(planner.shot.sequence), 0) AS highest_sequence
        FROM planner.shot
        WHERE planner.shot.plan_id = _plan_id
          AND planner.shot.shot_setup_id IS NULL
    ),
    shots_to_unassign AS (
        SELECT
            planner.shot.shot_id,
            highest_unassigned_sequence.highest_sequence
                + ROW_NUMBER() OVER (
                    ORDER BY
                        planner.shot.sequence,
                        planner.shot.created_at,
                        planner.shot.shot_id
                ) AS new_sequence
        FROM planner.shot
        CROSS JOIN highest_unassigned_sequence
        WHERE planner.shot.plan_id = _plan_id
          AND planner.shot.shot_setup_id = _shot_setup_id
    ),
    unassigned_shots AS (
        UPDATE planner.shot
        SET shot_setup_id = NULL,
            sequence = shots_to_unassign.new_sequence
        FROM shots_to_unassign
        WHERE planner.shot.shot_id = shots_to_unassign.shot_id
        RETURNING planner.shot.shot_id
    ),
    deleted_setup AS (
        DELETE FROM planner.shot_setup
        WHERE planner.shot_setup.plan_id = _plan_id
          AND planner.shot_setup.shot_setup_id = _shot_setup_id
        RETURNING planner.shot_setup.*
    )
    SELECT deleted_setup.* FROM deleted_setup;
END;
$$;
