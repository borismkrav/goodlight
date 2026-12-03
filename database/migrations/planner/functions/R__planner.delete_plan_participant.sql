-- `planner.delete_plan_participant`: take one person off a plan, and return the id of their place on it.
--
-- `PlanParticipantService.remove_participant` calls this through
-- `DbService.call_sp_one_or_none`. Only the person's place on the plan is
-- deleted; the contact stays in the contact list. `_plan_id` is part of the
-- match, so a row of another plan deletes nothing and returns no row, which the
-- Python side reports as "not on this plan". Only the id comes back, because the
-- caller needs to know whether a row was deleted and nothing else; the
-- `DELETE` returns it itself, so the delete and the answer are one statement.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.delete_plan_participant(uuid, uuid);

CREATE FUNCTION planner.delete_plan_participant(
    _plan_id             uuid,
    _plan_participant_id uuid
)
RETURNS TABLE (plan_participant_id uuid)
LANGUAGE sql
AS $$
    DELETE FROM planner.plan_participant
    WHERE planner.plan_participant.plan_id = _plan_id
      AND planner.plan_participant.plan_participant_id = _plan_participant_id
    RETURNING planner.plan_participant.plan_participant_id;
$$;
