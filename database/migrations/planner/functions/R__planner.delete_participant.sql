-- `planner.delete_participant`: remove one contact, and return its id.
--
-- `ParticipantService.delete_participant` calls this through
-- `DbService.call_sp_one_or_none` after the person confirms the delete on the
-- Contacts page. The contact's ways to be reached and its places on plans are
-- deleted with it by `fk_contact_channel_participant` and
-- `fk_plan_participant_participant`, so the person disappears from every plan.
-- Only the id comes back, because the caller needs to know whether a row was
-- deleted and nothing else: `_owner_person_id` is part of the match, so a
-- contact of another person is not deleted and zero rows come back, which the
-- Python side reports as "not found". Returning the id from the `DELETE`
-- itself means the delete and the answer are one statement, and the contact is
-- not read through `planner.participants` only to be thrown away.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.delete_participant(uuid, uuid);

CREATE FUNCTION planner.delete_participant(
    _owner_person_id uuid,
    _participant_id  uuid
)
RETURNS TABLE (participant_id uuid)
LANGUAGE sql
AS $$
    DELETE FROM planner.participant
    WHERE planner.participant.owner_person_id = _owner_person_id
      AND planner.participant.participant_id = _participant_id
    RETURNING planner.participant.participant_id;
$$;
