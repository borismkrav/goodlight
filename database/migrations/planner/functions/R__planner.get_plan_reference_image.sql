-- `planner.get_plan_reference_image`: return the picture of one reference, or no row.
--
-- `PlanReferenceService.get_reference_image` calls this through
-- `DbService.call_sp_one_or_none` when the browser loads a tile's `<img>` from
-- `GET /api/plans/{plan_id}/references/{plan_reference_id}/image`. This is the
-- only function that reads `image_bytes`, so the picture is sent only to the
-- request that shows it. The join to `planner.plan_reference` checks that the
-- reference belongs to `_plan_id`, so a reference id from another plan returns
-- no row.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.get_plan_reference_image(uuid, uuid);

CREATE FUNCTION planner.get_plan_reference_image(
    _plan_id            uuid,
    _plan_reference_id  uuid
)
RETURNS SETOF planner.plan_reference_image
LANGUAGE sql
STABLE
AS $$
    SELECT planner.plan_reference_image.*
    FROM planner.plan_reference_image
    JOIN planner.plan_reference
        ON planner.plan_reference.plan_reference_id = planner.plan_reference_image.plan_reference_id
    WHERE planner.plan_reference.plan_id = _plan_id
      AND planner.plan_reference.plan_reference_id = _plan_reference_id;
$$;
