-- `planner.insert_participant`: save a new contact with its ways to be reached, and return it.
--
-- `ParticipantService.create_participant` calls this through
-- `DbService.call_sp_one_or_none` when the person saves the Add contact form.
-- The API has already trimmed the names, turned a blank one into null, and put
-- each channel address in its stored form (see `ParticipantEntry`).
--
-- `_contact_channels` is a JSON array of `{"channel_type": ..., "contact_address": ...}`.
-- Each entry becomes a row of `planner.contact_channel` owned by the new
-- participant. The rows get a creation time one millisecond apart, in the
-- order of the array, because every statement of a transaction reads the same
-- `now()` and the list is shown oldest first. The insert selects from
-- `planner.person`, so an unknown owner inserts nothing and the function
-- returns zero rows, which the Python side reports as `PersonNotFound`. The
-- function is `plpgsql` because it runs the two inserts in order and then reads
-- the new row from the view, which a single statement could not see.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.insert_participant(uuid, text, text, text, jsonb, text, jsonb);

CREATE FUNCTION planner.insert_participant(
    _owner_person_id  uuid,
    _first_name       text,
    _last_name        text,
    _display_name     text,
    _notes_json       jsonb,
    _notes_text       text,
    _contact_channels jsonb
)
RETURNS SETOF planner.participants
LANGUAGE plpgsql
AS $$
DECLARE
    inserted_participant_id uuid;
BEGIN
    INSERT INTO planner.participant (
        owner_person_id, first_name, last_name, display_name, notes_json, notes_text
    )
    SELECT
        planner.person.person_id, _first_name, _last_name, _display_name, _notes_json, _notes_text
    FROM planner.person
    WHERE planner.person.person_id = _owner_person_id
    RETURNING planner.participant.participant_id INTO inserted_participant_id;

    IF inserted_participant_id IS NULL THEN
        RETURN;
    END IF;

    INSERT INTO planner.contact_channel (participant_id, channel_type, contact_address, created_at)
    SELECT
        inserted_participant_id,
        entered_channel.channel_entry ->> 'channel_type',
        entered_channel.channel_entry ->> 'contact_address',
        now() + entered_channel.place_in_list * interval '1 millisecond'
    FROM jsonb_array_elements(_contact_channels)
        WITH ORDINALITY AS entered_channel (channel_entry, place_in_list);

    RETURN QUERY
    SELECT *
    FROM planner.participants
    WHERE planner.participants.participant_id = inserted_participant_id;
END;
$$;
