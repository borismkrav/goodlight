-- `planner.list_person`: return every person, oldest first.
--
-- `UserService.list_people` calls this through `DbService.call_sp_many`.
-- The home page shows these rows as the profiles a visitor can choose from,
-- and shows the create-profile screen when there are none. `person_id`
-- breaks a tie between rows created at the same instant, so the order is
-- the same on every call. The rows come from the view `planner.persons`, so
-- each carries `photo_updated_at` for the profile's avatar.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- return type.

DROP FUNCTION IF EXISTS planner.list_person();

CREATE FUNCTION planner.list_person()
RETURNS SETOF planner.persons
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.persons
    ORDER BY planner.persons.created_at, planner.persons.person_id;
$$;
