-- `planner.list_participants`: return every contact one person saved, archived ones included.
--
-- `ParticipantService.list_participants` calls this through
-- `DbService.call_sp_many` when the Contacts page, or the People tab's picker,
-- loads. Archived contacts are returned too, with `is_archived` true: the
-- Contacts page shows them behind its "Show archived" switch, and the picker
-- leaves them out. Rows come back oldest first with `participant_id` breaking
-- a tie, so the order does not change between visits; the screen sorts them by
-- name. `_owner_person_id` is the whole filter, so one person never reads
-- another person's contacts. An empty list means the person saved none.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.list_participants(uuid);

CREATE FUNCTION planner.list_participants(
    _owner_person_id uuid
)
RETURNS SETOF planner.participants
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.participants
    WHERE planner.participants.owner_person_id = _owner_person_id
    ORDER BY planner.participants.created_at,
             planner.participants.participant_id;
$$;
