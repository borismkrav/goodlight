-- `planner.list_stored_location_options`: return every card stored for one
-- plan and one scouted-for place.
--
-- `planner.list_location_options` leaves rejected cards out of the screen and
-- reads one session. A search still needs the names of every place the plan has
-- shown or rejected in any of its sessions, so it does not suggest the same place
-- again. The scouted-for place is the locality, the borough, the
-- neighborhood, and the named landmark of the schedule the cards were found
-- for (each is null when the schedule did not name it), so places found for
-- an earlier city or borough are not held against a new one. The borough and
-- neighborhood are compared ignoring case, the same way the schedule service
-- compares them.
-- The cards are read from the view `planner.location_options`, which carries
-- each place's name.

DROP FUNCTION IF EXISTS planner.list_stored_location_options(uuid);
DROP FUNCTION IF EXISTS planner.list_stored_location_options(uuid, text, text);
DROP FUNCTION IF EXISTS planner.list_stored_location_options(uuid, text, text, text, text);

CREATE FUNCTION planner.list_stored_location_options(
    _plan_id                  uuid,
    _scouted_for_locality_id  text,
    _scouted_for_sublocality  text,
    _scouted_for_neighborhood text,
    _scouted_for_poi_id       text
)
RETURNS SETOF planner.location_options
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.location_options
    WHERE plan_id = _plan_id
      AND scouted_for_locality_id IS NOT DISTINCT FROM _scouted_for_locality_id
      AND lower(scouted_for_sublocality) IS NOT DISTINCT FROM lower(_scouted_for_sublocality)
      AND lower(scouted_for_neighborhood) IS NOT DISTINCT FROM lower(_scouted_for_neighborhood)
      AND scouted_for_poi_id IS NOT DISTINCT FROM _scouted_for_poi_id
    ORDER BY session_id, position;
$$;
