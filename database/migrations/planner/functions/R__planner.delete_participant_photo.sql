-- `planner.delete_participant_photo`: remove a contact's avatar photo and return the contact.
--
-- `ParticipantService.remove_participant_photo` calls this through
-- `DbService.call_sp_one_or_none` when the Edit contact form is saved after
-- Remove photo. A contact with no photo is not an error: the update changes
-- nothing visible and the contact comes back unchanged. Zero rows come back
-- only when the person does not own the contact, which the Python side reports
-- as "not found".
--
-- The contact is read back from the view `planner.participants`, so
-- `photo_updated_at` is null and every avatar goes back to the initials. This
-- function is `plpgsql` so the read runs after the update and sees it.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.delete_participant_photo(uuid, uuid);

CREATE FUNCTION planner.delete_participant_photo(
    _owner_person_id uuid,
    _participant_id  uuid
)
RETURNS SETOF planner.participants
LANGUAGE plpgsql
AS $$
DECLARE
    changed_participant_id uuid;
BEGIN
    UPDATE planner.participant
    SET photo_bytes = NULL,
        photo_updated_at = NULL
    WHERE planner.participant.owner_person_id = _owner_person_id
      AND planner.participant.participant_id = _participant_id
    RETURNING planner.participant.participant_id INTO changed_participant_id;

    IF changed_participant_id IS NULL THEN
        RETURN;
    END IF;

    RETURN QUERY
    SELECT *
    FROM planner.participants
    WHERE planner.participants.participant_id = changed_participant_id;
END;
$$;
