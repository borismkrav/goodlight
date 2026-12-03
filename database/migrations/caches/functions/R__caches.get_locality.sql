-- `caches.get_locality`: return the locality with this id.
--
-- A poi row and a shoot schedule store `locality_id`. Loading the landmark
-- also loads this locality so the timezone on the locality can be returned
-- with the landmark.
--
-- `_locality_id` is the argument. A bare `locality_id` in the `WHERE` would be
-- the column, and the condition would match every row.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS caches.get_locality(text);

CREATE FUNCTION caches.get_locality(
    _locality_id text
)
RETURNS SETOF caches.locality
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM caches.locality
    WHERE caches.locality.locality_id = _locality_id;
$$;
