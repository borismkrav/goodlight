-- `planner.upsert_person_photo`: store a person's profile photo and return the person.
--
-- `UserService.store_person_photo` calls this through
-- `DbService.call_sp_one_or_none` when the settings page uploads a photo.
-- A person has at most one photo, so a second upload replaces the bytes and
-- moves `updated_at` to now. The new time changes the photo URL the API
-- builds, which makes the browser load the new photo instead of a cached copy.
--
-- The insert selects from `planner.person`, so an unknown `person_id`
-- inserts nothing and the function returns zero rows, which the Python side
-- reports as `PersonNotFound`. Without that, the foreign key would raise a
-- database error. The person is read back from the view `planner.persons`,
-- so the settings page receives the new `photo_updated_at` and every avatar
-- shows the photo at once.
--
-- This function is `plpgsql`, not `sql`. A `sql` function is checked when it
-- is created, and `ON CONFLICT (person_id)` needs `pk_person_photo`, which a
-- repeatable script creates after the functions. `plpgsql` checks the
-- statement when the function runs.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS planner.upsert_person_photo(uuid, bytea);

CREATE FUNCTION planner.upsert_person_photo(
    _person_id   uuid,
    _image_bytes bytea
)
RETURNS SETOF planner.persons
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO planner.person_photo (person_id, image_bytes)
    SELECT planner.person.person_id, _image_bytes
    FROM planner.person
    WHERE planner.person.person_id = _person_id
    ON CONFLICT (person_id)
    DO UPDATE SET image_bytes = EXCLUDED.image_bytes,
                  updated_at = now();

    RETURN QUERY
        SELECT *
        FROM planner.persons
        WHERE planner.persons.person_id = _person_id;
END;
$$;
