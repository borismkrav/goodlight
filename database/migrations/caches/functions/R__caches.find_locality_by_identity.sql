-- `caches.find_locality_by_identity`: return the locality for this name, state, and country.
--
-- The state is `administrative_area_level_1`. A null state matches a stored
-- null state. The application uses this after the geocoder picks a match, so
-- an existing row can keep its timezone instead of computing a new one.
--
-- Argument names start with `_` so `_locality` is the argument and `locality`
-- is the column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS caches.find_locality_by_identity(text, text, text);

CREATE FUNCTION caches.find_locality_by_identity(
    _locality                    text,
    _administrative_area_level_1 text,
    _country_code                text
)
RETURNS SETOF caches.locality
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM caches.locality
    WHERE lower(caches.locality.locality) = lower(_locality)
      AND lower(coalesce(caches.locality.administrative_area_level_1, ''))
          = lower(coalesce(_administrative_area_level_1, ''))
      AND lower(caches.locality.country_code) = lower(_country_code);
$$;
