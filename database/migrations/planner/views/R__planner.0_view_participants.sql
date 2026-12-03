-- Create the view `planner.participants`.
--
-- One row per `planner.participant` row: every column of the table except
-- `photo_bytes`, plus two values the Contacts page and the People tab show on
-- each contact.
-- `contact_channels` is a JSON array of the participant's rows of
-- `planner.contact_channel`, oldest first, each in the shape of the table's own
-- columns; it is an empty array when the participant has none. `plan_count` is
-- the number of plans the participant is on, which the delete confirmation uses
-- to say how many plans the person will be removed from.
--
-- Both values are read here so a list of contacts needs one query and not one
-- more for every contact.
--
-- `photo_updated_at` is the time the contact's photo was uploaded, or null when
-- it has none. The application turns it into the avatar's photo URL. The view
-- never carries `photo_bytes`, so a list of contacts stays small; the bytes are
-- read by `planner.get_participant_photo`. It is the last column because
-- `CREATE OR REPLACE VIEW` can only add columns at the end.
--
-- Every stored function that returns a participant to the application reads it
-- from this view, so a new participant field reaches all of them by being added
-- here.
--
-- This is a repeatable script, so it is edited in place. Its name starts with
-- `0_` so Flyway runs it before the stored functions that return its row
-- type: repeatable scripts run in alphabetical order, and `0` sorts before
-- every letter.

CREATE OR REPLACE VIEW planner.participants AS
SELECT
    planner.participant.participant_id,
    planner.participant.owner_person_id,
    planner.participant.first_name,
    planner.participant.last_name,
    planner.participant.display_name,
    planner.participant.notes_json,
    planner.participant.notes_text,
    planner.participant.is_archived,
    planner.participant.created_at,
    planner.participant.updated_at,
    COALESCE(
        (
            SELECT jsonb_agg(
                to_jsonb(participant_contact_channel)
                ORDER BY participant_contact_channel.created_at, participant_contact_channel.contact_channel_id
            )
            FROM planner.contact_channel AS participant_contact_channel
            WHERE participant_contact_channel.participant_id = planner.participant.participant_id
        ),
        '[]'::jsonb
    ) AS contact_channels,
    (
        SELECT count(*)::integer
        FROM planner.plan_participant
        WHERE planner.plan_participant.participant_id = planner.participant.participant_id
    ) AS plan_count,
    planner.participant.photo_updated_at
FROM planner.participant;
