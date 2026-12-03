-- `planner.update_shot`: replace the text, setup, type, notes, and planned kit items of one shot.
--
-- `ShotService` calls this through `DbService.call_sp_one_or_none` when the
-- person saves the edit form. All editable fields are written, so the service
-- merges the person's change with the stored row first and passes the
-- complete result. `_plan_id` is part of the match, so a shot id that belongs
-- to another plan changes nothing and returns no row, which the service
-- reports as "not on this plan". The capture status, the review status, and
-- the reference picture are not touched: they have their own functions. Neither
-- is the shot's own block on the shoot day, which lives in
-- `planner.timeline_entry`, so editing a shot's text never moves its block.
--
-- `_plan_gear_ids` is the whole new list of kit items for the shot, so the
-- shot's rows in `planner.shot_plan_gear` are deleted and written again in the
-- order of the list. The statements run one after another and the shot is
-- read from the view `planner.shots` last, so the returned row carries the new
-- text and the new `plan_gear_ids`. Every statement is limited to a shot of
-- `_plan_id`, so a shot id from another plan changes nothing.
--
-- When the form moves the shot to another setup, the shot goes to the end of
-- that setup, so it does not take the place of a shot already there. A shot
-- left in its own setup keeps its number. A moved shot also changes which
-- setup block on the shoot day it belongs to, so
-- `planner.sync_setup_blocks_with_shots` moves its block to the end of the new
-- setup's block (or adds one there), after the shot row is written.
--
-- The function is `plpgsql` because it calls `planner.sync_setup_blocks_with_shots`,
-- a function that Flyway creates after this one (repeatable scripts run in
-- alphabetical order), and `plpgsql` looks a called function up only when it runs.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.update_shot(uuid, uuid, text, text, text, uuid);
DROP FUNCTION IF EXISTS planner.update_shot(uuid, uuid, uuid, text, text, text, text, uuid[]);
DROP FUNCTION IF EXISTS planner.update_shot(uuid, uuid, uuid, text, text, text, time, uuid[]);
DROP FUNCTION IF EXISTS planner.update_shot(uuid, uuid, uuid, text, text, text, integer, text, text, uuid[]);
DROP FUNCTION IF EXISTS planner.update_shot(uuid, uuid, uuid, text, text, text, text, text, uuid[]);

CREATE FUNCTION planner.update_shot(
    _plan_id        uuid,
    _shot_id        uuid,
    _shot_setup_id  uuid,
    _title          text,
    _description    text,
    _shot_type      text,
    _pose           text,
    _lighting       text,
    _plan_gear_ids  uuid[]
)
RETURNS SETOF planner.shots
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE planner.shot
    SET sequence = CASE
            WHEN planner.shot.shot_setup_id IS NOT DISTINCT FROM _shot_setup_id
                THEN planner.shot.sequence
            ELSE (
                SELECT COALESCE(MAX(other_shot.sequence), 0) + 1
                FROM planner.shot AS other_shot
                WHERE other_shot.plan_id = _plan_id
                  AND other_shot.shot_setup_id IS NOT DISTINCT FROM _shot_setup_id
            )
        END,
        shot_setup_id = _shot_setup_id,
        title = _title,
        description = _description,
        shot_type = _shot_type,
        pose = _pose,
        lighting = _lighting
    WHERE planner.shot.plan_id = _plan_id
      AND planner.shot.shot_id = _shot_id;

    DELETE FROM planner.shot_plan_gear
    USING planner.shot
    WHERE planner.shot_plan_gear.shot_id = planner.shot.shot_id
      AND planner.shot.plan_id = _plan_id
      AND planner.shot.shot_id = _shot_id;

    INSERT INTO planner.shot_plan_gear (shot_id, plan_gear_id, sequence)
    SELECT planner.shot.shot_id, planned_item.plan_gear_id, planned_item.place_in_list
    FROM planner.shot
    CROSS JOIN unnest(_plan_gear_ids) WITH ORDINALITY AS planned_item (plan_gear_id, place_in_list)
    WHERE planner.shot.plan_id = _plan_id
      AND planner.shot.shot_id = _shot_id;

    PERFORM planner.sync_setup_blocks_with_shots(_plan_id);

    RETURN QUERY
    SELECT planner.shots.*
    FROM planner.shots
    WHERE planner.shots.plan_id = _plan_id
      AND planner.shots.shot_id = _shot_id;
END;
$$;
