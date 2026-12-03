-- `planner.insert_contact_channel`: add one way to contact a person, and return the new row.
--
-- `UserService` calls this through `DbService.call_sp_one_or_none` when the
-- person adds a channel on the personal settings page. The API has already
-- checked the address and put it in its stored form (see
-- `V1.004.000__planner.contact_channel.sql`).
--
-- The insert selects from `planner.person`, so an unknown `person_id`
-- inserts nothing and the function returns zero rows, which the Python side
-- reports as `PersonNotFound`. Without that, the foreign key would raise a
-- database error. An address the person already added is refused by
-- `uq_contact_channel_person_contact_address`, and the Python side reports that
-- error as a duplicate.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS planner.insert_contact_channel(uuid, varchar, varchar);

CREATE FUNCTION planner.insert_contact_channel(
    _person_id       uuid,
    _channel_type    varchar,
    _contact_address varchar
)
RETURNS SETOF planner.contact_channel
LANGUAGE sql
AS $$
    INSERT INTO planner.contact_channel (person_id, channel_type, contact_address)
    SELECT planner.person.person_id, _channel_type, _contact_address
    FROM planner.person
    WHERE planner.person.person_id = _person_id
    RETURNING *;
$$;
