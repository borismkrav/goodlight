-- `planner.update_person`: replace the profile fields of one person and return the row.
--
-- `UserService.update_person` calls this through
-- `DbService.call_sp_one_or_none` when the settings page saves. The page
-- sends every editable field, so each column is overwritten, and
-- `updated_at` is set to the time of the save so the page can show
-- "Last updated". `person_id` and `created_at` stay as they were. Zero rows
-- come back when the id is unknown, which the Python side reports as
-- `PersonNotFound`.
--
-- The saved row is read back from the view `planner.persons`, so this
-- function returns the same columns as `planner.get_person`, including
-- `photo_updated_at`. The settings page puts the returned person in place of
-- the old one, and without that column the avatar would lose its photo.
-- This function is `plpgsql` so the read runs after the update and sees it.
--
-- Argument names start with `_` so `_locality` is the argument and
-- `locality` is the column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. To
-- change the function, edit this file; do not add a new versioned script.
--
-- The DROP line comes first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS planner.update_person(
    uuid, text, text, text, varchar, text[], text, text, text
);

CREATE FUNCTION planner.update_person(
    _person_id                   uuid,
    _first_name                  text,
    _last_name                   text,
    _preferred_name              text,
    _level                       varchar,
    _genres                      text[],
    _locality                    text,
    _administrative_area_level_1 text,
    _country                     text
)
RETURNS SETOF planner.persons
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE planner.person
    SET first_name = _first_name,
        last_name = _last_name,
        preferred_name = _preferred_name,
        level = _level,
        genres = _genres,
        locality = _locality,
        administrative_area_level_1 = _administrative_area_level_1,
        country = _country,
        updated_at = now()
    WHERE planner.person.person_id = _person_id;

    RETURN QUERY
        SELECT *
        FROM planner.persons
        WHERE planner.persons.person_id = _person_id;
END;
$$;
