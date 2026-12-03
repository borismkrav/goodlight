-- `planner.list_plan_sessions`: return the sessions of the given plans.
--
-- `PlanService` calls this through `DbService.call_sp_many` after it loads
-- plans, and copies each row onto the `sessions` list of the plan it belongs to.
-- One call takes every plan id on the screen, so the plans list reads its sessions
-- with one query and not one query per plan. Each plan's sessions come back oldest
-- first, so the first one for a plan is the one that was created with it.
-- `session_id` breaks a tie when two rows share a timestamp. An empty array
-- returns zero rows.
--
-- Each row also carries `cost_usd`, the session's USD cost from
-- `planner.get_session_token_usage`, so the session list shows what each session cost
-- without the service asking once per session. The totalling rule stays in that
-- one function. `plan_name` is the plan's name, so a row has the same columns as
-- the rows of `planner.list_person_sessions`.
--
-- `_plan_ids` is the argument. A bare `plan_id` in the `WHERE` would be the
-- column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.list_plan_sessions(uuid[]);

CREATE FUNCTION planner.list_plan_sessions(
    _plan_ids uuid[]
)
RETURNS TABLE (
    session_id   uuid,
    plan_id           uuid,
    plan_name         text,
    person_id         uuid,
    session_name text,
    is_archived       boolean,
    created_at        timestamp with time zone,
    cost_usd          numeric
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        planner.session.session_id,
        planner.session.plan_id,
        planner.plan.plan_name,
        planner.session.person_id,
        planner.session.session_name,
        planner.session.is_archived,
        planner.session.created_at,
        session_usage.cost_usd
    FROM planner.session
    JOIN planner.plan
        ON planner.plan.plan_id = planner.session.plan_id
    CROSS JOIN LATERAL planner.get_session_token_usage(
        planner.session.session_id
    ) AS session_usage
    WHERE planner.session.plan_id = ANY(_plan_ids)
    ORDER BY planner.session.created_at, planner.session.session_id;
$$;
