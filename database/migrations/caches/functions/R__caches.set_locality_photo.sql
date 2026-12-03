-- `caches.set_locality_photo`: store the photo lookup result for one locality.
--
-- A null `_photo_url` records that the lookup found nothing. The lookup
-- time is set here, so the stored time and the stored result always match.
-- The statement returns the locality row it changed, which is empty when
-- the id does not exist.
--
-- Argument names start with `_` so the `SET` and `WHERE` clauses name the
-- column they use. A bare name such as `photo_url` would be the column,
-- not the argument.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS caches.set_locality_photo(text, text);

CREATE FUNCTION caches.set_locality_photo(
    _locality_id text,
    _photo_url   text
)
RETURNS SETOF caches.locality
LANGUAGE sql
AS $$
    UPDATE caches.locality
    SET photo_url = _photo_url,
        photo_looked_up_at = now()
    WHERE caches.locality.locality_id = _locality_id
    RETURNING *;
$$;
