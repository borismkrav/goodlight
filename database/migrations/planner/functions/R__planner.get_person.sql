-- `planner.get_person`: return the person with this id, or no row.
--
-- `UserService.get_person` calls this through
-- `DbService.call_sp_one_or_none`. The browser sends the chosen
-- `person_id` in the `X-Person-Id` header, and the API loads that person
-- before it runs a gear or plan route. No row means the id is unknown. The
-- row comes from the view `planner.persons`, so it carries
-- `photo_updated_at` for the avatar's photo URL.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- return type.

DROP FUNCTION IF EXISTS planner.get_person(uuid);

CREATE FUNCTION planner.get_person(_person_id uuid)
RETURNS SETOF planner.persons
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.persons
    WHERE planner.persons.person_id = _person_id;
$$;
