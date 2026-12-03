-- `caches.get_locality_photo`: return the cached photo for this locality, if fresh.
--
-- No row means the caller must look the photo up: the locality was never
-- looked up, or the last lookup is older than its time to live. A row with a
-- null `photo_url` is a fresh miss, so the caller does not ask again yet. A
-- found photo is fresh for 30 days and a miss for 3 days, because someone may
-- add a photo later. The time to live is computed here, so changing it is an
-- edit to this file. The plan screen reads `photo_url` straight from the
-- `caches.locality` row and ignores the time to live, so a stale photo stays
-- on screen until the next lookup replaces it.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS caches.get_locality_photo(text);

CREATE FUNCTION caches.get_locality_photo(
    _locality_id text
)
RETURNS TABLE (photo_url text)
LANGUAGE sql
STABLE
AS $$
    SELECT caches.locality.photo_url
    FROM caches.locality
    WHERE caches.locality.locality_id = _locality_id
      AND caches.locality.photo_looked_up_at IS NOT NULL
      AND caches.locality.photo_looked_up_at > now() - CASE
            WHEN caches.locality.photo_url IS NULL THEN interval '3 days'
            ELSE interval '30 days'
          END;
$$;
