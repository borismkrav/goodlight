-- `planner.get_person_photo`: return a person's profile photo, or no row.
--
-- `UserService.get_person_photo` calls this through
-- `DbService.call_sp_one_or_none` when the browser loads an avatar image
-- from `GET /api/people/{person_id}/photo`. This is the only function that
-- reads `image_bytes`, so the photo is sent only to the request that shows
-- it. No row means the person has no photo or the id is unknown; the route
-- answers 404 in both cases.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- return type.

DROP FUNCTION IF EXISTS planner.get_person_photo(uuid);

CREATE FUNCTION planner.get_person_photo(_person_id uuid)
RETURNS SETOF planner.person_photo
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.person_photo
    WHERE planner.person_photo.person_id = _person_id;
$$;
