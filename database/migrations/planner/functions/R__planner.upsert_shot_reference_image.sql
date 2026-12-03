-- `planner.upsert_shot_reference_image`: store or replace the reference picture of one shot.
--
-- `ShotService.set_reference_image` calls this through
-- `DbService.call_sp_one_or_none` with the picture already shrunk to a JPEG.
-- One statement writes the picture row and sets
-- `planner.shot.reference_image_updated_at`, so the shot never says it has a
-- picture that is not stored. The picture insert and the shot update both
-- start from the same lookup, which checks that the shot belongs to
-- `_plan_id`: a shot id from another plan stores nothing and returns no row.
-- The updated shot is returned without image bytes, read from the view
-- `planner.shots` after the update so it carries `plan_gear_ids`.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.upsert_shot_reference_image(uuid, uuid, bytea);

CREATE FUNCTION planner.upsert_shot_reference_image(
    _plan_id      uuid,
    _shot_id      uuid,
    _image_bytes  bytea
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
    stored_image AS (
        INSERT INTO planner.shot_reference_image (shot_id, image_bytes)
        SELECT shot_of_plan.shot_id, _image_bytes
        FROM shot_of_plan
        ON CONFLICT (shot_id) DO UPDATE
            SET image_bytes = EXCLUDED.image_bytes,
                updated_at = now()
    )
    UPDATE planner.shot
    SET reference_image_updated_at = now()
    FROM shot_of_plan
    WHERE planner.shot.shot_id = shot_of_plan.shot_id;

    SELECT planner.shots.*
    FROM planner.shots
    WHERE planner.shots.plan_id = _plan_id
      AND planner.shots.shot_id = _shot_id;
$$;
