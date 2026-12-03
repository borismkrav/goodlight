-- `planner.delete_plan`: remove one plan and the rows that belong only to it.
--
-- `PlanService.delete_plan` calls this through `DbService.call_sp_one_or_none`.
-- Location cards, shoot schedules (including the proposed versions that were
-- never approved), shoot locations, and the pairings between them belong to
-- this plan alone, so they are removed in the same statement as the plan row.
-- The plan's sessions in `planner.session` go with it, because `fk_session_plan` is
-- `ON DELETE CASCADE`, and their session turns in `planner.message` go with them,
-- because `fk_message_session` is `ON DELETE CASCADE`. The plan's gear list in
-- `planner.plan_gear` goes with it the same way, through `fk_plan_gear_plan`.
-- `caches.locality` and `caches.poi` are shared lookups. A later plan can
-- reuse a city or landmark this plan already resolved, so those rows stay.
--
-- Only the id of the deleted plan comes back, and no row means no plan had this
-- id. The plan is not read first through `planner.plans_with_current_pairing`,
-- because the route that calls this answers with no body and nothing uses the
-- plan as it was. The deletes can run in any order because Postgres checks these
-- foreign keys when the whole statement ends.

DROP FUNCTION IF EXISTS planner.delete_plan(uuid);

CREATE FUNCTION planner.delete_plan(
    _plan_id uuid
)
RETURNS TABLE (plan_id uuid)
LANGUAGE sql
AS $$
    WITH deleted_location_options AS (
        DELETE FROM planner.location_option
        WHERE plan_id = _plan_id
    ),
    deleted_pairings AS (
        DELETE FROM planner.shoot_schedule_location
        WHERE plan_id = _plan_id
    ),
    deleted_locations AS (
        DELETE FROM planner.shoot_location
        WHERE plan_id = _plan_id
    ),
    deleted_schedules AS (
        DELETE FROM planner.shoot_schedule
        WHERE plan_id = _plan_id
    ),
    deleted_plan AS (
        DELETE FROM planner.plan
        WHERE plan_id = _plan_id
        RETURNING planner.plan.plan_id
    )
    SELECT deleted_plan.plan_id
    FROM deleted_plan;
$$;
