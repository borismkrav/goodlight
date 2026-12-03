-- `planner.upsert_participant_photo`: store a contact's avatar photo and return the contact.
--
-- `ParticipantService.store_participant_photo` calls this through
-- `DbService.call_sp_one_or_none` when the Add contact or Edit contact form
-- is saved with a new photo. A second upload replaces the bytes and moves
-- `photo_updated_at` to now. The new time changes the photo URL the API builds,
-- which makes the browser load the new photo instead of a cached copy.
--
-- `_owner_person_id` is part of the match, so a contact of another person
-- changes nothing and the function returns zero rows, which the Python side
-- reports as "not found". The contact is read back from the view
-- `planner.participants`, so the form receives the new `photo_updated_at` and
-- every avatar of the contact shows the photo at once. `updated_at` is not
-- changed: a photo upload does not move it for a person either.
--
-- This function is `plpgsql` so the read runs after the update and sees it.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.upsert_participant_photo(uuid, uuid, bytea);

CREATE FUNCTION planner.upsert_participant_photo(
    _owner_person_id uuid,
    _participant_id  uuid,
    _photo_bytes     bytea
)
RETURNS SETOF planner.participants
LANGUAGE plpgsql
AS $$
DECLARE
    changed_participant_id uuid;
BEGIN
    UPDATE planner.participant
    SET photo_bytes = _photo_bytes,
        photo_updated_at = now()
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
