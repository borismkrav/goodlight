-- `planner.set_plan_archived`: set whether one plan is archived.
--
-- `PlanService.set_plan_archived` calls this when the user archives or
-- restores a row on the plans list.
-- The session turns, the location cards, and the cached city and landmark
-- stay. A later user message is rejected while `is_archived` is true.
-- Zero rows come back when the id is unknown.

DROP FUNCTION IF EXISTS planner.set_plan_archived(uuid, boolean);

CREATE FUNCTION planner.set_plan_archived(
    _plan_id uuid,
    _is_archived boolean
)
RETURNS SETOF planner.plans_with_current_pairing
LANGUAGE sql
AS $$
    UPDATE planner.plan
    SET is_archived = _is_archived
    WHERE planner.plan.plan_id = _plan_id;

    SELECT *
    FROM planner.plans_with_current_pairing
    WHERE planner.plans_with_current_pairing.plan_id = _plan_id;
$$;
