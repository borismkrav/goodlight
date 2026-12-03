-- `planner.set_participant_archived`: archive a contact, or put an archived one back, and return it.
--
-- `ParticipantService.set_participant_archived` calls this through
-- `DbService.call_sp_one_or_none` for Archive and Unarchive in a contact's
-- menu. An archived contact is no longer offered when the person adds someone
-- to a plan (`planner.insert_plan_participant` refuses it), but it stays on
-- every plan it is already on, so this function does not touch
-- `planner.plan_participant`. `updated_at` moves to now. No row comes back when
-- the person does not own the contact. The function is `plpgsql` so the row is
-- read from the view after the update; one statement would read the old flag.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.set_participant_archived(uuid, uuid, boolean);

CREATE FUNCTION planner.set_participant_archived(
    _owner_person_id uuid,
    _participant_id  uuid,
    _is_archived     boolean
)
RETURNS SETOF planner.participants
LANGUAGE plpgsql
AS $$
DECLARE
    changed_participant_id uuid;
BEGIN
    UPDATE planner.participant
    SET is_archived = _is_archived,
        updated_at = now()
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
