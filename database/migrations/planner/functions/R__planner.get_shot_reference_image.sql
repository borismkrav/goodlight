-- `planner.get_shot_reference_image`: return the reference picture of one shot, or no row.
--
-- `ShotService.get_reference_image` calls this through
-- `DbService.call_sp_one_or_none` when the browser loads a shot card's `<img>`
-- from `GET /api/plans/{plan_id}/shots/{shot_id}/reference-image`. This is the
-- only function that reads `image_bytes`, so the picture is sent only to the
-- request that shows it. The join to `planner.shot` checks that the shot
-- belongs to `_plan_id`, so a shot id from another plan returns no row.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.get_shot_reference_image(uuid, uuid);

CREATE FUNCTION planner.get_shot_reference_image(
    _plan_id  uuid,
    _shot_id  uuid
)
RETURNS SETOF planner.shot_reference_image
LANGUAGE sql
STABLE
AS $$
    SELECT planner.shot_reference_image.*
    FROM planner.shot_reference_image
    JOIN planner.shot
        ON planner.shot.shot_id = planner.shot_reference_image.shot_id
    WHERE planner.shot.plan_id = _plan_id
      AND planner.shot.shot_id = _shot_id;
$$;
