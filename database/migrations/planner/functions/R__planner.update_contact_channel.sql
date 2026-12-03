-- `planner.update_contact_channel`: change the type and address of one contact channel, and return the row.
--
-- `UserService` calls this through `DbService.call_sp_one_or_none` when the
-- person edits a channel on the personal settings page. The page sends the
-- whole channel, so both columns are replaced; the type can change too,
-- such as a number saved as `phone` that is really `mobile`.
--
-- The row must belong to `_person_id` as well as match `_contact_channel_id`,
-- so a request cannot change a channel of a different person. Zero rows come
-- back when no channel matches both, which the Python side reports as not
-- found. An address the person already has on another row is refused by
-- `uq_contact_channel_person_contact_address`, as on insert.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS planner.update_contact_channel(uuid, uuid, varchar, varchar);

CREATE FUNCTION planner.update_contact_channel(
    _person_id          uuid,
    _contact_channel_id uuid,
    _channel_type       varchar,
    _contact_address    varchar
)
RETURNS SETOF planner.contact_channel
LANGUAGE sql
AS $$
    UPDATE planner.contact_channel
    SET channel_type = _channel_type,
        contact_address = _contact_address
    WHERE planner.contact_channel.contact_channel_id = _contact_channel_id
      AND planner.contact_channel.person_id = _person_id
    RETURNING *;
$$;
