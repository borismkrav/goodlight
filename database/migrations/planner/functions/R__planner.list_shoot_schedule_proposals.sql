-- `planner.list_shoot_schedule_proposals`: return the schedule versions that
-- were proposed in one session, oldest first.
--
-- `PlanService.get_plan_session` calls this through `DbService.call_sp_many` so
-- the session screen can draw each proposal card from its row: the schedule it
-- shows, and its status. A proposal is a `planner.shoot_schedule` row whose
-- `proposed_in_session_id` is this session. It is `proposed` while it waits for
-- Approve and `confirmed` once approved, and it keeps its session after approval,
-- so an approved card still finds its row. The session message that places the
-- card carries only the row's id, because the status changes after the
-- message is stored and a stored turn is not edited.
--
-- The rows come from `planner.shoot_schedules`, so each carries the schedule
-- as one `shoot_schedule` JSON object.
--
-- `_session_id` is the argument. Argument names start with `_` so they never
-- read as a column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The DROP
-- comes first because `CREATE OR REPLACE` cannot change the return type.

DROP FUNCTION IF EXISTS planner.list_shoot_schedule_proposals(uuid);

CREATE FUNCTION planner.list_shoot_schedule_proposals(
    _session_id uuid
)
RETURNS SETOF planner.shoot_schedules
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.shoot_schedules
    WHERE planner.shoot_schedules.proposed_in_session_id = _session_id
    ORDER BY planner.shoot_schedules.created_at,
             planner.shoot_schedules.shoot_schedule_id;
$$;
