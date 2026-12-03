-- `planner.insert_plan_participant`: put one or several of a person's contacts on a plan in one call, and return the new ids.
--
-- `PlanParticipantService.add_participants` calls this through
-- `DbService.call_sp_many` when the person presses Add to plan on the People
-- tab, so a whole crew is added with one request and one transaction instead of
-- one request per person. `_participants` is a JSON array of objects with
-- `participant_id` and `plan_role`, in the order the person listed them.
--
-- The call is all or nothing. A contact can be added only when it belongs to
-- `_owner_person_id` and is not archived; that is where the rule "an archived
-- contact cannot be added to a plan" lives. The function first counts the
-- requested contacts that pass, and when the count is lower than the number
-- requested it inserts nothing and returns zero rows, which the Python side
-- reports as one refusal. Otherwise one `INSERT` adds every row, so when a
-- contact is already on the plan, `uq_plan_participant_plan_participant`
-- refuses that statement, no row is added, and the Python side reports a
-- duplicate. Because a refusal never leaves half of a crew on the plan, the
-- People tab can keep the whole form open and let the person correct it.
--
-- `created_at` orders the People tab's list, and every row of one `INSERT`
-- would get the same `now()`. Each row therefore gets `now()` plus one
-- microsecond per position in the request, so the list keeps the order the
-- person listed the people in. `updated_at` starts equal to `created_at`. Only
-- the new ids come back, because the caller needs to know that rows were
-- written and the tab loads the list again.
--
-- The caller has already checked that the person owns `_plan_id`. The function
-- is `plpgsql` because the count must be checked before the insert runs.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

-- The name stays singular, like the table, and the file keeps its name because
-- Flyway refuses to run once an applied repeatable script is deleted. The first
-- drop removes the version that took one contact, whose parameters differ, so
-- the two do not live side by side as overloads.
DROP FUNCTION IF EXISTS planner.insert_plan_participant(uuid, uuid, uuid, text);
DROP FUNCTION IF EXISTS planner.insert_plan_participant(uuid, uuid, jsonb);

CREATE FUNCTION planner.insert_plan_participant(
    _plan_id         uuid,
    _owner_person_id uuid,
    _participants    jsonb
)
RETURNS TABLE (plan_participant_id uuid)
LANGUAGE plpgsql
AS $$
DECLARE
    requested_count integer := jsonb_array_length(_participants);
    addable_count   integer;
BEGIN
    SELECT count(*)
    INTO addable_count
    FROM jsonb_array_elements(_participants) AS requested_participant (entry)
    JOIN planner.participant
      ON planner.participant.participant_id = (requested_participant.entry ->> 'participant_id')::uuid
     AND planner.participant.owner_person_id = _owner_person_id
     AND NOT planner.participant.is_archived;

    IF addable_count <> requested_count THEN
        RETURN;
    END IF;

    RETURN QUERY
    WITH inserted_plan_participant AS (
        INSERT INTO planner.plan_participant (plan_id, participant_id, plan_role, created_at, updated_at)
        SELECT
            _plan_id,
            (requested_participant.entry ->> 'participant_id')::uuid,
            requested_participant.entry ->> 'plan_role',
            now() + requested_participant.position * interval '1 microsecond',
            now() + requested_participant.position * interval '1 microsecond'
        FROM jsonb_array_elements(_participants) WITH ORDINALITY AS requested_participant (entry, position)
        RETURNING planner.plan_participant.plan_participant_id, planner.plan_participant.created_at
    )
    SELECT inserted_plan_participant.plan_participant_id
    FROM inserted_plan_participant
    ORDER BY inserted_plan_participant.created_at;
END;
$$;
