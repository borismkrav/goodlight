-- `planner.set_session_archived`: set whether one session is archived.
--
-- `PlanService.set_session_archived` calls this when the user archives or restores
-- a session in the session list beside the open session. It writes `is_archived` and
-- nothing else, so the name, the type, the owner, and the stored turns stay. A
-- later user message to an archived session is rejected. Zero rows come back when
-- the id is unknown, which the Python side reports as `SessionNotFound`.
--
-- Argument names start with `_` so `_is_archived` is the argument and
-- `is_archived` is the column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.set_session_archived(uuid, boolean);

CREATE FUNCTION planner.set_session_archived(
    _session_id uuid,
    _is_archived     boolean
)
RETURNS SETOF planner.session
LANGUAGE sql
AS $$
    UPDATE planner.session
    SET is_archived = _is_archived
    WHERE planner.session.session_id = _session_id
    RETURNING *;
$$;
