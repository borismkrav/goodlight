-- `planner.update_plan_participant_role`: change the role of one person on a plan, and return the row.
--
-- `PlanParticipantService.change_role` calls this through
-- `DbService.call_sp_one_or_none` when the person edits a role on the People
-- tab. `_plan_id` is part of the match, so a row of another plan changes
-- nothing and returns no row, which the Python side reports as "not on this
-- plan". An archived participant's role can still be changed, because the
-- person stays on the plan. `updated_at` moves to now. The function is
-- `plpgsql` so the row is read from the view after the update.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.update_plan_participant_role(uuid, uuid, text);

CREATE FUNCTION planner.update_plan_participant_role(
    _plan_id             uuid,
    _plan_participant_id uuid,
    _plan_role           text
)
RETURNS SETOF planner.plan_participants
LANGUAGE plpgsql
AS $$
DECLARE
    changed_plan_participant_id uuid;
BEGIN
    UPDATE planner.plan_participant
    SET plan_role = _plan_role,
        updated_at = now()
    WHERE planner.plan_participant.plan_id = _plan_id
      AND planner.plan_participant.plan_participant_id = _plan_participant_id
    RETURNING planner.plan_participant.plan_participant_id INTO changed_plan_participant_id;

    IF changed_plan_participant_id IS NULL THEN
        RETURN;
    END IF;

    RETURN QUERY
    SELECT *
    FROM planner.plan_participants
    WHERE planner.plan_participants.plan_participant_id = changed_plan_participant_id;
END;
$$;
