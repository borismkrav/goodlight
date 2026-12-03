-- `planner.approve_shoot_schedule_proposal`: make a proposed schedule version
-- the plan's confirmed schedule and return the plan.
--
-- `PlanService.approve_shoot_schedule_proposal` calls this through
-- `DbService.call_sp_one_or_none` when the user presses Approve on a proposal
-- card. A proposal is already a `planner.shoot_schedule` row, with status
-- `proposed`, so approving it changes that row instead of copying its schedule
-- into a new one.
--
-- This function owns only the check that the row may be approved. It reads the
-- proposed row with `FOR UPDATE`, so two simultaneous approves cannot both pass
-- the `proposed` check, and the second one gets zero rows. It then hands the
-- row to `planner.make_shoot_schedule_version_current`, which confirms the
-- version, pairs it with a location, makes the pairing current, and sets the
-- plan stage. That function holds the rules for what happens to the location
-- and to the stage, because `planner.insert_confirmed_shoot_schedule` ends the
-- same way.
--
-- Zero rows come back when the row is not a version of this plan, is not
-- `proposed`, or the plan's current schedule is not `confirmed` (there is no
-- confirmed schedule to change). The Python side reports that as a rejected
-- approval. This function is `plpgsql` because it locks the row before it calls
-- the shared function.
--
-- Argument names start with `_` so a bare name such as `plan_id` is the column.

DROP FUNCTION IF EXISTS planner.approve_shoot_schedule_proposal(
    uuid, uuid, timestamp with time zone
);

CREATE FUNCTION planner.approve_shoot_schedule_proposal(
    _plan_id                    uuid,
    _proposed_shoot_schedule_id uuid,
    _approved_at                timestamp with time zone
)
RETURNS SETOF planner.plans_with_current_pairing
LANGUAGE plpgsql
AS $$
DECLARE
    proposed_schedule planner.shoot_schedule;
BEGIN
    SELECT * INTO proposed_schedule
    FROM planner.shoot_schedule
    WHERE planner.shoot_schedule.shoot_schedule_id = _proposed_shoot_schedule_id
      AND planner.shoot_schedule.plan_id = _plan_id
      AND planner.shoot_schedule.shoot_schedule_status = 'proposed'
    FOR UPDATE;
    IF NOT FOUND THEN
        RETURN;
    END IF;

    RETURN QUERY
    SELECT *
    FROM planner.make_shoot_schedule_version_current(
        _plan_id => _plan_id,
        _shoot_schedule_id => proposed_schedule.shoot_schedule_id,
        _confirmed_at => _approved_at
    );
END;
$$;
