-- `caches.find_pois_by_name`: return every landmark with this name.
--
-- The match ignores case. One row lets the application skip the geocoder and
-- return that landmark's locality. More than one row means the name is shared.
--
-- `_poi_name` is the argument. A bare `poi_name` in the `WHERE` would be the
-- column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS caches.find_pois_by_name(text);

CREATE FUNCTION caches.find_pois_by_name(
    _poi_name text
)
RETURNS SETOF caches.poi
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM caches.poi
    WHERE lower(caches.poi.poi_name) = lower(_poi_name);
$$;
