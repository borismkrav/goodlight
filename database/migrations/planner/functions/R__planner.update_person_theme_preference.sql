-- `planner.update_person_theme_preference`: store the color theme a person picked, and return the person.
--
-- `UserService.update_person_theme_preference` calls this through
-- `DbService.call_sp_one_or_none` as soon as the person clicks a theme on the
-- personal settings page. Only `theme_preference` changes. `updated_at`
-- stays as it was, because it is the "Last updated" time of the profile
-- fields that Save Changes stores, and a theme click does not go through
-- Save Changes. Zero rows come back when the person id is unknown, which the
-- Python side reports as `PersonNotFound`. The check `ck_person_theme_preference`
-- refuses any value other than `system`, `light`, or `dark`.
--
-- The saved row is read back from the view `planner.persons`, so this
-- function returns the same columns as `planner.get_person`, and the page can
-- put the returned person in place of the old one. This function is
-- `plpgsql` so the read runs after the update and sees it.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS planner.update_person_theme_preference(uuid, varchar);

CREATE FUNCTION planner.update_person_theme_preference(
    _person_id        uuid,
    _theme_preference varchar
)
RETURNS SETOF planner.persons
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE planner.person
    SET theme_preference = _theme_preference
    WHERE planner.person.person_id = _person_id;

    RETURN QUERY
        SELECT *
        FROM planner.persons
        WHERE planner.persons.person_id = _person_id;
END;
$$;
