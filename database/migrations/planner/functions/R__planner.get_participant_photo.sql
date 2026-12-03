-- `planner.get_participant_photo`: return a contact's avatar photo, or no row.
--
-- `ParticipantService.get_participant_photo` calls this through
-- `DbService.call_sp_one_or_none` when the browser loads an avatar image from
-- `GET /api/participants/{participant_id}/photo`. This is the only function
-- that reads `photo_bytes`, so the photo is sent only to the request that shows
-- it. No row means the contact has no photo or the id is unknown; the route
-- answers 404 in both cases.
--
-- The function takes no owner. An `<img>` tag cannot send the `X-Person-Id`
-- header, so the photo is found by the contact's id alone, the same as a
-- person's profile photo is found by the person's id. The id is a random UUID,
-- and only a person who can list the contact is told it.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.get_participant_photo(uuid);

CREATE FUNCTION planner.get_participant_photo(_participant_id uuid)
RETURNS TABLE (photo_bytes bytea)
LANGUAGE sql
STABLE
AS $$
    SELECT planner.participant.photo_bytes
    FROM planner.participant
    WHERE planner.participant.participant_id = _participant_id
      AND planner.participant.photo_bytes IS NOT NULL;
$$;
