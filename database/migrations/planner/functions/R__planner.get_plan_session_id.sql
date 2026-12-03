-- `planner.get_plan_session_id`: return a session id when that session belongs to the plan.
--
-- `PlanService.assert_session_in_plan` calls this through
-- `DbService.call_sp_one_or_none`. A route with both ids in its path uses it
-- so one plan's URL cannot read another plan's session. Zero rows mean the session
-- is not one of this plan's sessions, which the Python side reports as
-- `SessionNotFound`. The call does not price the session.
--
-- `_plan_id` and `_session_id` are the arguments. A bare name in the `WHERE`
-- would be the column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.get_plan_session_id(uuid, uuid);

CREATE FUNCTION planner.get_plan_session_id(
    _plan_id uuid,
    _session_id uuid
)
RETURNS TABLE (
    session_id uuid
)
LANGUAGE sql
STABLE
AS $$
    SELECT planner.session.session_id
    FROM planner.session
    WHERE planner.session.plan_id = _plan_id
      AND planner.session.session_id = _session_id;
$$;
