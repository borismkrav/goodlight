-- `planner.stage_for_shoot_schedule_location`: say which plan stage a pairing
-- belongs to.
--
-- When the plan goes back to an earlier pairing (an edit is discarded, or the
-- user restores a previous version), its `plan_status` must match what that
-- pairing was showing. The stage is not stored per pairing. It is derived in
-- the `stage` column of `planner.shoot_schedule_locations_with_details`, and
-- this function only reads it, so the rule lives in one place.
--
-- The function returns null when the id is unknown.

DROP FUNCTION IF EXISTS planner.stage_for_shoot_schedule_location(uuid);

CREATE FUNCTION planner.stage_for_shoot_schedule_location(
    _shoot_schedule_location_id uuid
)
RETURNS text
LANGUAGE sql
STABLE
AS $$
    SELECT planner.shoot_schedule_locations_with_details.stage
    FROM planner.shoot_schedule_locations_with_details
    WHERE planner.shoot_schedule_locations_with_details.shoot_schedule_location_id
        = _shoot_schedule_location_id;
$$;
