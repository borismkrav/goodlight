-- `planner.delete_plan_reference`: remove one reference from a plan's mood board, and return it.
--
-- `PlanReferenceService.delete_reference` calls this through
-- `DbService.call_sp_one_or_none`. `_plan_id` is part of the match, so a
-- reference id that belongs to another plan deletes nothing and returns no row.
-- The picture row of an uploaded reference goes with it, because
-- `fk_plan_reference_image_reference` is `ON DELETE CASCADE`. The row returned
-- is the reference as it was, without image bytes.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.delete_plan_reference(uuid, uuid);

CREATE FUNCTION planner.delete_plan_reference(
    _plan_id            uuid,
    _plan_reference_id  uuid
)
RETURNS SETOF planner.plan_reference
LANGUAGE sql
AS $$
    DELETE FROM planner.plan_reference
    WHERE planner.plan_reference.plan_id = _plan_id
      AND planner.plan_reference.plan_reference_id = _plan_reference_id
    RETURNING *;
$$;
