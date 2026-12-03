-- `caches.get_poi`: return the landmark row for this id.
--
-- A plan stores `poi_id` when the user named a landmark. The location step
-- loads that row for the name and coordinates on the single card.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS caches.get_poi(text);

CREATE FUNCTION caches.get_poi(
    _poi_id text
)
RETURNS SETOF caches.poi
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM caches.poi
    WHERE caches.poi.poi_id = _poi_id;
$$;
