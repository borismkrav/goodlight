-- `planner.list_shoot_schedule_locations`: return every pairing of one plan.
--
-- `PlanService.list_shoot_schedule_locations` calls this through
-- `DbService.call_sp_many` for the plan's history list. The `current` pairing
-- and every `previous` pairing come back with their schedule and location
-- columns, newest first, so the user can see each earlier schedule and the
-- place that went with it. `shoot_schedule_location_id` breaks a tie when two
-- rows share a timestamp.

DROP FUNCTION IF EXISTS planner.list_shoot_schedule_locations(uuid);

CREATE FUNCTION planner.list_shoot_schedule_locations(
    _plan_id uuid
)
RETURNS SETOF planner.shoot_schedule_locations_with_details
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.shoot_schedule_locations_with_details
    WHERE planner.shoot_schedule_locations_with_details.plan_id = _plan_id
    ORDER BY created_at DESC, shoot_schedule_location_id DESC;
$$;
