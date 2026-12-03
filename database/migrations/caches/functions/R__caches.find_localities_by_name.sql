-- `caches.find_localities_by_name`: return every locality with this name.
--
-- The match ignores case. One row lets the application skip the geocoder.
-- More than one row means the name is shared, so the application geocodes
-- and ranks the matches instead of picking a stored row.
--
-- `_locality` is the argument. A bare `locality` in the `WHERE` would be the
-- column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS caches.find_localities_by_name(text);

CREATE FUNCTION caches.find_localities_by_name(
    _locality text
)
RETURNS SETOF caches.locality
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM caches.locality
    WHERE lower(caches.locality.locality) = lower(_locality);
$$;
