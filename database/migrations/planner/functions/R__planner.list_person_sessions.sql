-- `planner.list_person_sessions`: return every session of a person, newest first.
--
-- `SessionService.list_sessions` calls this through `DbService.call_sp_many` for the
-- session rail. The rail filters the list to one plan's sessions, to the sessions with
-- no plan, or shows all of them, so this returns every session the person owns and
-- the service keeps the ones the filter asks for.
--
-- Each row carries `plan_name`, the name of the plan the session belongs to, or
-- null for a session with no plan, so a rail row can say which plan it is about
-- without a second request. `cost_usd` is the session's USD cost from
-- `planner.get_session_token_usage`. Sessions come back newest first, with `session_id`
-- breaking a tie, because the rail shows the newest session on top.
--
-- `_person_id` is the argument. A bare `person_id` in the `WHERE` would be the
-- column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.list_person_sessions(uuid);

CREATE FUNCTION planner.list_person_sessions(
    _person_id uuid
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
    LEFT JOIN planner.plan
        ON planner.plan.plan_id = planner.session.plan_id
    CROSS JOIN LATERAL planner.get_session_token_usage(
        planner.session.session_id
    ) AS session_usage
    WHERE planner.session.person_id = _person_id
    ORDER BY planner.session.created_at DESC, planner.session.session_id DESC;
$$;
