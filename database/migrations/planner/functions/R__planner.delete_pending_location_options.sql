-- `planner.delete_pending_location_options`: clear one session's pending ready cards.
--
-- A later message in the session replaces those cards. The names are captured in
-- Python before this delete, and sent back as names not to suggest, so the next
-- suggestion does not repeat them. Approved cards stay. Unresolved cards are
-- removed by `planner.delete_unresolved_location_options`. Deleting the pending
-- rows frees their positions, because `(session_id, position)` is unique.

DROP FUNCTION IF EXISTS planner.delete_pending_location_options(uuid);

CREATE FUNCTION planner.delete_pending_location_options(
    _session_id uuid
)
RETURNS SETOF planner.location_option
LANGUAGE sql
AS $$
    DELETE FROM planner.location_option
    WHERE session_id = _session_id
      AND card_state = 'ready'
      AND selection_status = 'pending'
    RETURNING *;
$$;
