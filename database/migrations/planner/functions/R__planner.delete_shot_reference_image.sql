-- `planner.delete_shot_reference_image`: remove the reference picture of one shot.
--
-- `ShotService.remove_reference_image` calls this through
-- `DbService.call_sp_one_or_none` when the person removes a shot's picture. One
-- statement deletes the picture row and clears
-- `planner.shot.reference_image_updated_at`, so the shot goes back to showing
-- the placeholder. `_plan_id` is part of the match, so a shot id from another
-- plan changes nothing and returns no row. A shot that had no picture is
-- returned unchanged, which makes the call safe to repeat. The shot is read from
-- the view `planner.shots` after the update, so it carries `plan_gear_ids`.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.delete_shot_reference_image(uuid, uuid);

CREATE FUNCTION planner.delete_shot_reference_image(
    _plan_id  uuid,
    _shot_id  uuid
)
RETURNS SETOF planner.shots
LANGUAGE sql
AS $$
    WITH shot_of_plan AS (
        SELECT planner.shot.shot_id
        FROM planner.shot
        WHERE planner.shot.plan_id = _plan_id
          AND planner.shot.shot_id = _shot_id
    ),
    deleted_image AS (
        DELETE FROM planner.shot_reference_image
        USING shot_of_plan
        WHERE planner.shot_reference_image.shot_id = shot_of_plan.shot_id
        RETURNING planner.shot_reference_image.shot_id
    )
    UPDATE planner.shot
    SET reference_image_updated_at = NULL
    FROM shot_of_plan
    WHERE planner.shot.shot_id = shot_of_plan.shot_id;

    SELECT planner.shots.*
    FROM planner.shots
    WHERE planner.shots.plan_id = _plan_id
      AND planner.shots.shot_id = _shot_id;
$$;
