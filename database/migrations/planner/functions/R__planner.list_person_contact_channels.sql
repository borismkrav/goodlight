-- `planner.list_person_contact_channels`: return the ways to contact a person.
--
-- `UserService` calls this through `DbService.call_sp_many` when the
-- personal settings page loads its contact list. Rows come back oldest
-- first, so a channel the person just added appears at the end of the list
-- and the rows do not jump around between visits. `contact_channel_id`
-- breaks a tie between two rows made in the same instant. An empty list
-- means the person has added none, and is also what an unknown person id
-- returns.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS planner.list_person_contact_channels(uuid);

CREATE FUNCTION planner.list_person_contact_channels(
    _person_id uuid
)
RETURNS SETOF planner.contact_channel
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.contact_channel
    WHERE planner.contact_channel.person_id = _person_id
    ORDER BY planner.contact_channel.created_at,
             planner.contact_channel.contact_channel_id;
$$;
