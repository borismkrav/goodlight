-- `planner.list_location_options`: return the visible cards of one session.
--
-- Ready cards that are still pending or approved are returned. Unresolved
-- cards are returned so the screen can offer a retry. Rejected
-- cards are left out so a later visit does not show them again.
--
-- Each session of a plan has its own set of cards, so the session is the key. The
-- cards are read from the view `planner.location_options`, so each one comes
-- back with its place's name, coordinates, and photo. The caller compares each
-- card's `scouted_for_locality_id` and `scouted_for_poi_id` with the plan's
-- schedule to tell which cards are outdated.

DROP FUNCTION IF EXISTS planner.list_location_options(uuid);

CREATE FUNCTION planner.list_location_options(
    _session_id uuid
)
RETURNS SETOF planner.location_options
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.location_options
    WHERE session_id = _session_id
      AND (
          card_state = 'unresolved'
          OR selection_status IN ('pending', 'approved')
      )
    ORDER BY position;
$$;
