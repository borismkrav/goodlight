-- `planner.delete_contact_channel`: remove one contact channel, and return the removed row.
--
-- `UserService` calls this through `DbService.call_sp_one_or_none` when the
-- person deletes a channel on the personal settings page. The row must
-- belong to `_person_id` as well as match `_contact_channel_id`, so a request
-- cannot delete a channel of a different person. The removed row comes back
-- so the Python side can tell a real delete from a channel that was not
-- there: zero rows means no channel matched both ids, which it reports as
-- not found.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS planner.delete_contact_channel(uuid, uuid);

CREATE FUNCTION planner.delete_contact_channel(
    _person_id          uuid,
    _contact_channel_id uuid
)
RETURNS SETOF planner.contact_channel
LANGUAGE sql
AS $$
    DELETE FROM planner.contact_channel
    WHERE planner.contact_channel.contact_channel_id = _contact_channel_id
      AND planner.contact_channel.person_id = _person_id
    RETURNING *;
$$;
