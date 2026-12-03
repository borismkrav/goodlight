-- `planner.delete_person_photo`: remove a person's profile photo and return the person.
--
-- `UserService.remove_person_photo` calls this through
-- `DbService.call_sp_one_or_none` when the settings page's Remove button is
-- pressed. A person with no photo is not an error: the delete removes
-- nothing and the person comes back unchanged. Zero rows come back only when
-- the id is unknown, which the Python side reports as `PersonNotFound`.
--
-- The person is read back from the view `planner.persons`, so
-- `photo_updated_at` is null and every avatar goes back to the initials.
-- This function is `plpgsql` so the read runs after the delete and sees it.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS planner.delete_person_photo(uuid);

CREATE FUNCTION planner.delete_person_photo(_person_id uuid)
RETURNS SETOF planner.persons
LANGUAGE plpgsql
AS $$
BEGIN
    DELETE FROM planner.person_photo
    WHERE planner.person_photo.person_id = _person_id;

    RETURN QUERY
        SELECT *
        FROM planner.persons
        WHERE planner.persons.person_id = _person_id;
END;
$$;
