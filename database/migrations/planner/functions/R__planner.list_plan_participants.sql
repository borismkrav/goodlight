-- `planner.list_plan_participants`: return the people on one plan.
--
-- `PlanParticipantService.list_plan_participants` calls this through
-- `DbService.call_sp_many` when the People tab loads and when the PDF is
-- drawn. Each row is a participant joined to its place on the plan, so it has
-- the name, the notes, and the ways to reach the person next to the role. The
-- order is the time the person was added, oldest first, with
-- `plan_participant_id` breaking a tie. An archived participant is returned
-- too: archiving keeps a person on the plans they are already on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.list_plan_participants(uuid);

CREATE FUNCTION planner.list_plan_participants(
    _plan_id uuid
)
RETURNS SETOF planner.plan_participants
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.plan_participants
    WHERE planner.plan_participants.plan_id = _plan_id
    ORDER BY planner.plan_participants.added_to_plan_at,
             planner.plan_participants.plan_participant_id;
$$;
