-- `planner.insert_person`: write a new row to `planner.person` and return it.
--
-- `UserService.create_person` calls this through `DbService.call_sp_one`.
-- Onboarding sends the name, the preferred name, the skill level, and the
-- genres. `person_id`, `created_at`, and `updated_at` come from the column
-- defaults, and the location columns stay null until the person saves a home
-- city on the settings page (`planner.update_person`).
--
-- The new row is read back from the view `planner.persons`, so this function
-- returns the same columns as `planner.get_person`. `photo_updated_at` is
-- null, because a new person has no photo yet.
--
-- This function is `plpgsql`, not `sql`, because it runs two statements and
-- the second needs the `person_id` the first one generated.
--
-- Argument names start with `_` so each value in `VALUES` names the column
-- it fills.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- return type.

DROP FUNCTION IF EXISTS planner.insert_person(text, text, text, varchar, text[]);

CREATE FUNCTION planner.insert_person(
    _first_name     text,
    _last_name      text,
    _preferred_name text,
    _level          varchar,
    _genres         text[]
)
RETURNS SETOF planner.persons
LANGUAGE plpgsql
AS $$
DECLARE
    new_person_id uuid;
BEGIN
    INSERT INTO planner.person (
        first_name,
        last_name,
        preferred_name,
        level,
        genres
    )
    VALUES (
        _first_name,
        _last_name,
        _preferred_name,
        _level,
        _genres
    )
    RETURNING person_id INTO new_person_id;

    RETURN QUERY
        SELECT *
        FROM planner.persons
        WHERE planner.persons.person_id = new_person_id;
END;
$$;
