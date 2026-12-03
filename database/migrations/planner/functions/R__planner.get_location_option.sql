-- `planner.get_location_option`: return one location card by id.
--
-- The card is read from the view `planner.location_options`, so it comes back
-- with its place's name, coordinates, and photo from `caches.poi`. Zero rows
-- mean the id is unknown.

DROP FUNCTION IF EXISTS planner.get_location_option(text);

CREATE FUNCTION planner.get_location_option(
    _location_option_id text
)
RETURNS SETOF planner.location_options
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.location_options
    WHERE location_option_id = _location_option_id;
$$;
