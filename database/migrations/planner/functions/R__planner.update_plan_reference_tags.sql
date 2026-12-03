-- `planner.update_plan_reference_tags`: replace the tags of one reference of a plan.
--
-- `PlanReferenceService.update_tags` calls this through
-- `DbService.call_sp_one_or_none` with tags the API already cleaned (trimmed,
-- lowercase, no repeats). `_plan_id` is part of the match, so a reference id
-- that belongs to another plan changes nothing and returns no row, which the
-- service reports as "not on this plan". `updated_at` moves to now.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.update_plan_reference_tags(uuid, uuid, text[]);

CREATE FUNCTION planner.update_plan_reference_tags(
    _plan_id            uuid,
    _plan_reference_id  uuid,
    _tags               text[]
)
RETURNS SETOF planner.plan_reference
LANGUAGE sql
AS $$
    UPDATE planner.plan_reference
    SET tags = _tags,
        updated_at = now()
    WHERE planner.plan_reference.plan_id = _plan_id
      AND planner.plan_reference.plan_reference_id = _plan_reference_id
    RETURNING *;
$$;
