-- `planner.get_plan_custom_image`: return a plan's custom hero picture, or no row.
--
-- `PlanCustomImageService.get_custom_image` calls this through
-- `DbService.call_sp_one_or_none` when the browser loads the hero's `<img>`
-- from `GET /api/plans/{plan_id}/custom-image`. This is the only function that
-- reads `image_bytes` for the browser, so the picture is sent only to the
-- request that shows it. No row means the plan has no custom image or the id is
-- unknown; the route answers 404 in both cases.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.get_plan_custom_image(uuid);

CREATE FUNCTION planner.get_plan_custom_image(_plan_id uuid)
RETURNS SETOF planner.plan_custom_image
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.plan_custom_image
    WHERE planner.plan_custom_image.plan_id = _plan_id;
$$;
