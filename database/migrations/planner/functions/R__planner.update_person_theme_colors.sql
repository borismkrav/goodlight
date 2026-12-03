-- `planner.update_person_theme_colors`: store the colors a person chose for the app, and return the person.
--
-- `UserService.update_person_theme_colors` calls this through
-- `DbService.call_sp_one_or_none` after the person picks a color on the
-- Appearance settings page, or presses Reset to default. All four colors are
-- written together: a null argument clears that color, so the app goes back to
-- its built-in color for it, and four nulls is the reset. Only the theme
-- color columns change. `updated_at` stays as it was, because it is the "Last
-- updated" time of the profile fields that Save Changes stores. Zero rows come
-- back when the person id is unknown, which the Python side reports as
-- `PersonNotFound`. The check `ck_person_theme_colors` refuses any value that
-- is not a lowercase `#rrggbb` hex color.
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

DROP FUNCTION IF EXISTS planner.update_person_theme_colors(uuid, varchar, varchar, varchar, varchar);

CREATE FUNCTION planner.update_person_theme_colors(
    _person_id             uuid,
    _theme_primary_color   varchar,
    _theme_secondary_color varchar,
    _theme_tertiary_color  varchar,
    _theme_neutral_color   varchar
)
RETURNS SETOF planner.persons
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE planner.person
    SET theme_primary_color = _theme_primary_color,
        theme_secondary_color = _theme_secondary_color,
        theme_tertiary_color = _theme_tertiary_color,
        theme_neutral_color = _theme_neutral_color
    WHERE planner.person.person_id = _person_id;

    RETURN QUERY
        SELECT *
        FROM planner.persons
        WHERE planner.persons.person_id = _person_id;
END;
$$;
