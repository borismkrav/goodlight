-- `planner.update_session_name`: replace the title of one session and return the row.
--
-- `PlanService.update_session_name` calls this when the user renames a session. It
-- writes `session_name` and nothing else, so the type, the owner, and `created_at`
-- cannot change through it. Zero rows come back when the id is unknown, which
-- the Python side reports as `SessionNotFound`.
--
-- Argument names start with `_` so `_session_name` is the argument and
-- `session_name` is the column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.update_session_name(uuid, text);

CREATE FUNCTION planner.update_session_name(
    _session_id    uuid,
    _session_name  text
)
RETURNS SETOF planner.session
LANGUAGE sql
AS $$
    UPDATE planner.session
    SET session_name = _session_name
    WHERE planner.session.session_id = _session_id
    RETURNING *;
$$;
