-- `planner.update_person_units`: store the units a person picked, and return the person.
--
-- `UserService.update_person_units` calls this through
-- `DbService.call_sp_one_or_none` as soon as the person clicks a unit on the
-- Appearance settings page. Both units are stored every time, because the
-- page sends the temperature unit and the distance unit together. Only those
-- two columns change. `updated_at` stays as it was, because it is the "Last
-- updated" time of the profile fields that Save Changes stores. Zero rows
-- come back when the person id is unknown, which the Python side reports as
-- `PersonNotFound`. The check `ck_person_units` refuses any value other than
-- the units the frontend knows.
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

DROP FUNCTION IF EXISTS planner.update_person_units(uuid, varchar, varchar);

CREATE FUNCTION planner.update_person_units(
    _person_id        uuid,
    _temperature_unit varchar,
    _distance_unit    varchar
)
RETURNS SETOF planner.persons
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE planner.person
    SET temperature_unit = _temperature_unit,
        distance_unit = _distance_unit
    WHERE planner.person.person_id = _person_id;

    RETURN QUERY
        SELECT *
        FROM planner.persons
        WHERE planner.persons.person_id = _person_id;
END;
$$;
