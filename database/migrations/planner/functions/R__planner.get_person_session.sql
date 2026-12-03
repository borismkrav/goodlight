-- `planner.get_person_session`: return a session of this person, or no row.
--
-- `SessionService` calls this through `DbService.call_sp_one_or_none` before it
-- reads or writes a session from the session routes, and again after a rename or an
-- archive, so the screen gets the row in the same shape as the session list. The
-- row comes back only when the session belongs to `_person_id`, so one person
-- cannot reach another's session by guessing an id. No row means the id is
-- unknown or belongs to someone else, and the caller reports both the same
-- way.
--
-- The row has the same columns as `planner.list_person_sessions`: `plan_name` is
-- the name of the plan the session belongs to, or null for a session with no plan,
-- and `cost_usd` comes from `planner.get_session_token_usage`.
--
-- `_person_id` and `_session_id` are the arguments. A bare `person_id` or
-- `session_id` in the `WHERE` would be the column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.get_person_session(uuid, uuid);

CREATE FUNCTION planner.get_person_session(
    _person_id       uuid,
    _session_id uuid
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
    WHERE planner.session.session_id = _session_id
        AND planner.session.person_id = _person_id;
$$;
