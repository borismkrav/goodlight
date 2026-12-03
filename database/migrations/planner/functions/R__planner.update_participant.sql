-- `planner.update_participant`: replace one contact's names, notes, and ways to be reached, and return it.
--
-- `ParticipantService.update_participant` calls this through
-- `DbService.call_sp_one_or_none` when the person saves the Edit contact form.
-- The form sends the whole contact, so every field is replaced, and the
-- contact's `planner.contact_channel` rows are deleted and written again from
-- `_contact_channels` (see `planner.insert_participant` for its shape and for
-- the creation times). `updated_at` moves to now. The archive flag is not
-- changed here: `planner.set_participant_archived` owns it.
--
-- `_owner_person_id` is part of the match, so a contact of another person
-- changes nothing and the function returns zero rows, which the Python side
-- reports as "not found". The function is `plpgsql` because it runs the update,
-- the delete, and the insert in order and then reads the row from the view.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.update_participant(uuid, uuid, text, text, text, jsonb, text, jsonb);

CREATE FUNCTION planner.update_participant(
    _owner_person_id  uuid,
    _participant_id   uuid,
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
    updated_participant_id uuid;
BEGIN
    UPDATE planner.participant
    SET first_name = _first_name,
        last_name = _last_name,
        display_name = _display_name,
        notes_json = _notes_json,
        notes_text = _notes_text,
        updated_at = now()
    WHERE planner.participant.owner_person_id = _owner_person_id
      AND planner.participant.participant_id = _participant_id
    RETURNING planner.participant.participant_id INTO updated_participant_id;

    IF updated_participant_id IS NULL THEN
        RETURN;
    END IF;

    DELETE FROM planner.contact_channel
    WHERE planner.contact_channel.participant_id = updated_participant_id;

    INSERT INTO planner.contact_channel (participant_id, channel_type, contact_address, created_at)
    SELECT
        updated_participant_id,
        entered_channel.channel_entry ->> 'channel_type',
        entered_channel.channel_entry ->> 'contact_address',
        now() + entered_channel.place_in_list * interval '1 millisecond'
    FROM jsonb_array_elements(_contact_channels)
        WITH ORDINALITY AS entered_channel (channel_entry, place_in_list);

    RETURN QUERY
    SELECT *
    FROM planner.participants
    WHERE planner.participants.participant_id = updated_participant_id;
END;
$$;
