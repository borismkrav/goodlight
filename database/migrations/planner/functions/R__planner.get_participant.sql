-- `planner.get_participant`: return one contact of one person.
--
-- `ParticipantService.get_participant` calls this through
-- `DbService.call_sp_one_or_none`. `_owner_person_id` is part of the match, so
-- a contact id that belongs to another person returns no row, which the Python
-- side reports as "not found". The caller cannot tell a missing contact from
-- someone else's.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.get_participant(uuid, uuid);

CREATE FUNCTION planner.get_participant(
    _owner_person_id uuid,
    _participant_id  uuid
)
RETURNS SETOF planner.participants
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.participants
    WHERE planner.participants.owner_person_id = _owner_person_id
      AND planner.participants.participant_id = _participant_id;
$$;
