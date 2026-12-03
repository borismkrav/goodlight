-- `planner.set_plan_description`: store a plan's description.
--
-- `PlanService.set_plan_description` calls this when the person saves the
-- description on the Overview tab. It writes only `description_json`,
-- `description_text` and `description_revision`, so saving a description cannot
-- overwrite the status or the schedule the way `planner.update_plan` could. Both
-- values replace what was stored. A null `_description_json` with an empty
-- `_description_text` removes the description.
--
-- `_base_description_revision` is the revision the editor opened. The row is
-- changed only while it still has that revision, and the revision then goes up
-- by one. Zero rows come back when the id is unknown or when the revision has
-- moved on because another browser tab saved first; the Python side reads the
-- plan to tell the two apart (404 or 409). The function is PL/pgSQL so it can
-- return nothing when the update matched no row: a plain SQL function would run
-- its `SELECT` either way and return the other tab's row as if this save had
-- been stored.
--
-- Argument names start with `_` so `_description_json` is the argument and
-- `description_json` is the column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.set_plan_description(uuid, jsonb, text);
DROP FUNCTION IF EXISTS planner.set_plan_description(uuid, integer, jsonb, text);

CREATE FUNCTION planner.set_plan_description(
    _plan_id                    uuid,
    _base_description_revision  integer,
    _description_json           jsonb,
    _description_text           text
)
RETURNS SETOF planner.plans_with_current_pairing
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE planner.plan
    SET description_json = _description_json,
        description_text = _description_text,
        description_revision = planner.plan.description_revision + 1
    WHERE planner.plan.plan_id = _plan_id
      AND planner.plan.description_revision = _base_description_revision;

    IF NOT FOUND THEN
        RETURN;
    END IF;

    RETURN QUERY
    SELECT *
    FROM planner.plans_with_current_pairing
    WHERE planner.plans_with_current_pairing.plan_id = _plan_id;
END;
$$;
