-- `planner.approve_shoot_location`: store a place as the plan's shoot location,
-- make it the plan's approved location, and return the plan.
--
-- `PlanService._approve_place_as_shoot_location` calls this through
-- `DbService.call_sp_one_or_none` when the user confirms a schedule that names
-- a landmark, and `planner.approve_location_option` calls it when the user
-- approves a location card. `_poi_id` is the place's `caches.poi` row: the
-- card's own place, or the named landmark. `_label` is the card's short tag,
-- or null for a landmark, which has no card. The place's name, coordinates,
-- and photo are not copied: they stay on that `caches.poi` row, which is never
-- deleted, so the location stays readable after the card set is replaced by a
-- later search.
--
-- The new `planner.shoot_location` row and the pairing change are written by
-- this one function, so they are kept or thrown away together. With two
-- separate calls, a failure after the insert would leave a location row that
-- no pairing uses.
--
-- Whoever approves last wins, so a plan that already has an approved location
-- takes the new one too. Two cases:
--
-- - the current pairing has no location yet: the location is set on it and it
--   is stamped approved;
-- - the current pairing already has an approved location: a new pairing is added
--   for the same schedule with the new location, and it becomes `current`. The
--   old pairing, with its location, becomes `previous` and stays as history, the
--   same way a schedule change keeps the earlier schedule.
--
-- The plan stage becomes `approved` in both cases. Zero rows come back, and
-- nothing is written, when the plan has no current pairing, which the Python
-- side reports as `PlanNotFound`. This function is `plpgsql` because it needs
-- the generated location id and branches on what the current pairing holds.

DROP FUNCTION IF EXISTS planner.approve_shoot_location(uuid, uuid, timestamp with time zone);

DROP FUNCTION IF EXISTS planner.approve_shoot_location(uuid, text, text, timestamp with time zone);

DROP FUNCTION IF EXISTS planner.insert_shoot_location(uuid, text, text, timestamp with time zone);

CREATE FUNCTION planner.approve_shoot_location(
    _plan_id     uuid,
    _poi_id      text,
    _label       text,
    _approved_at timestamp with time zone
)
RETURNS SETOF planner.plans_with_current_pairing
LANGUAGE plpgsql
AS $$
DECLARE
    old_pairing                planner.shoot_schedule_location;
    inserted_shoot_location_id uuid;
    new_pairing_id             uuid;
BEGIN
    SELECT * INTO old_pairing
    FROM planner.shoot_schedule_location
    WHERE planner.shoot_schedule_location.plan_id = _plan_id
      AND planner.shoot_schedule_location.plan_association = 'current';
    IF NOT FOUND THEN
        RETURN;
    END IF;

    INSERT INTO planner.shoot_location (
        plan_id,
        poi_id,
        label,
        created_at
    )
    VALUES (
        _plan_id,
        _poi_id,
        _label,
        _approved_at
    )
    RETURNING planner.shoot_location.shoot_location_id INTO inserted_shoot_location_id;

    IF old_pairing.shoot_location_id IS NULL THEN
        UPDATE planner.shoot_schedule_location
        SET
            shoot_location_id = inserted_shoot_location_id,
            approved_at = _approved_at
        WHERE planner.shoot_schedule_location.shoot_schedule_location_id
            = old_pairing.shoot_schedule_location_id;
    ELSE
        INSERT INTO planner.shoot_schedule_location (
            plan_id,
            shoot_schedule_id,
            shoot_location_id,
            plan_association,
            approved_at,
            created_at
        )
        VALUES (
            _plan_id,
            old_pairing.shoot_schedule_id,
            inserted_shoot_location_id,
            'previous',
            _approved_at,
            _approved_at
        )
        RETURNING planner.shoot_schedule_location.shoot_schedule_location_id INTO new_pairing_id;

        PERFORM planner.set_current_shoot_schedule_location(
            _plan_id => _plan_id,
            _shoot_schedule_location_id => new_pairing_id
        );
    END IF;

    UPDATE planner.plan
    SET plan_status = 'approved'
    WHERE planner.plan.plan_id = _plan_id;

    RETURN QUERY
    SELECT *
    FROM planner.plans_with_current_pairing
    WHERE planner.plans_with_current_pairing.plan_id = _plan_id;
END;
$$;
