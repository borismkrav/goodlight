-- `planner.delete_unresolved_location_options`: clear one session's unresolved slots
-- before a retry.
--
-- Confirmed cards stay. The location step inserts new unresolved or ready rows
-- for the open positions after another attempt budget. Deleted rows are
-- returned so the Python caller can see how many slots were cleared.

DROP FUNCTION IF EXISTS planner.delete_unresolved_location_options(uuid);

CREATE FUNCTION planner.delete_unresolved_location_options(
    _session_id uuid
)
RETURNS SETOF planner.location_option
LANGUAGE sql
AS $$
    DELETE FROM planner.location_option
    WHERE session_id = _session_id
      AND card_state = 'unresolved'
    RETURNING *;
$$;
