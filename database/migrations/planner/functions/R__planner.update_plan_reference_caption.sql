-- `planner.update_plan_reference_caption`: change the caption of one reference of a plan.
--
-- `PlanReferenceService.update_caption` calls this through
-- `DbService.call_sp_one_or_none`. `_plan_id` is part of the match, so a
-- reference id that belongs to another plan changes nothing and returns no row,
-- which the service reports as "not on this plan". `updated_at` moves to now.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.update_plan_reference_caption(uuid, uuid, text);

CREATE FUNCTION planner.update_plan_reference_caption(
    _plan_id            uuid,
    _plan_reference_id  uuid,
    _caption            text
)
RETURNS SETOF planner.plan_reference
LANGUAGE sql
AS $$
    UPDATE planner.plan_reference
    SET caption = _caption,
        updated_at = now()
    WHERE planner.plan_reference.plan_id = _plan_id
      AND planner.plan_reference.plan_reference_id = _plan_reference_id
    RETURNING *;
$$;
