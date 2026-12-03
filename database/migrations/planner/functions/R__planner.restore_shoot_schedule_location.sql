-- `planner.restore_shoot_schedule_location`: bring an earlier pairing back as
-- the plan's current one and return the plan.
--
-- `PlanService.restore_shoot_schedule_location` calls this through
-- `DbService.call_sp_one_or_none` when the user picks a version from the
-- plan's history. The chosen pairing keeps its own schedule and its own
-- location, so a restore needs no new scouting. The plan stage is derived from
-- the pairing with `planner.stage_for_shoot_schedule_location`.
--
-- If the schedule the plan is showing now is an edit that was never confirmed,
-- it is marked `rejected` first, so the history does not keep a half-finished
-- version that nothing can use.
--
-- Zero rows come back when the pairing is not on this plan, is already the
-- current one, or belongs to a schedule that is not `confirmed`. The Python
-- side reports that as a rejected restore.

DROP FUNCTION IF EXISTS planner.restore_shoot_schedule_location(uuid, uuid);

CREATE FUNCTION planner.restore_shoot_schedule_location(
    _plan_id                    uuid,
    _shoot_schedule_location_id uuid
)
RETURNS SETOF planner.plans_with_current_pairing
LANGUAGE plpgsql
AS $$
DECLARE
    target_schedule_status text;
BEGIN
    SELECT planner.shoot_schedule.shoot_schedule_status INTO target_schedule_status
    FROM planner.shoot_schedule_location
    JOIN planner.shoot_schedule
        ON planner.shoot_schedule.shoot_schedule_id
            = planner.shoot_schedule_location.shoot_schedule_id
    WHERE planner.shoot_schedule_location.plan_id = _plan_id
      AND planner.shoot_schedule_location.shoot_schedule_location_id = _shoot_schedule_location_id
      AND planner.shoot_schedule_location.plan_association = 'previous';
    IF target_schedule_status IS DISTINCT FROM 'confirmed' THEN
        RETURN;
    END IF;

    UPDATE planner.shoot_schedule
    SET shoot_schedule_status = 'rejected'
    WHERE planner.shoot_schedule.shoot_schedule_id IN (
        SELECT planner.shoot_schedule_location.shoot_schedule_id
        FROM planner.shoot_schedule_location
        WHERE planner.shoot_schedule_location.plan_id = _plan_id
          AND planner.shoot_schedule_location.plan_association = 'current'
    )
      AND planner.shoot_schedule.shoot_schedule_status IN (
        'started', 'gathering_schedule', 'schedule_collected'
    );

    PERFORM planner.set_current_shoot_schedule_location(
        _plan_id => _plan_id,
        _shoot_schedule_location_id => _shoot_schedule_location_id
    );

    UPDATE planner.plan
    SET plan_status = planner.stage_for_shoot_schedule_location(
        _shoot_schedule_location_id => _shoot_schedule_location_id
    )
    WHERE planner.plan.plan_id = _plan_id;

    RETURN QUERY
    SELECT *
    FROM planner.plans_with_current_pairing
    WHERE planner.plans_with_current_pairing.plan_id = _plan_id;
END;
$$;
