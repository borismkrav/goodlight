-- `planner.get_messages`: return the turns of one session in order.
--
-- Two callers need different sets of rows. Rebuilding the list for the next
-- Claude call needs every turn, including the ones the application wrote to
-- steer Claude, because Claude must see the whole session. The session screen
-- needs only the turns the user should read. `_only_visible_to_user` picks
-- between them: true returns the rows where `is_visible_to_user` is true,
-- false returns every row. The filter lives here so each caller does not
-- repeat it.
-- `message_id` only grows, so `ORDER BY message_id` is the order the turns
-- were stored. Token columns come back with the row so a later read can sum
-- usage without a second query.
--
-- `_session_id` and `_only_visible_to_user` are the arguments. A bare
-- `session_id` in the `WHERE` would be the column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.get_messages(uuid, boolean);

CREATE FUNCTION planner.get_messages(
    _session_id       uuid,
    _only_visible_to_user  boolean
)
RETURNS SETOF planner.message
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.message
    WHERE planner.message.session_id = _session_id
        AND (
            NOT _only_visible_to_user
            OR planner.message.is_visible_to_user
        )
    ORDER BY planner.message.message_id;
$$;
