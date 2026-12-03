-- `planner.make_shoot_schedule_version_current`: make one schedule version the
-- plan's confirmed, current schedule and return the plan.
--
-- Two stored functions end the same way, so the steps live here once:
-- `planner.approve_shoot_schedule_proposal` (the user pressed Approve on a
-- proposal card) and `planner.insert_confirmed_shoot_schedule` (the user saved
-- an edit on the Overview tab). Each of them has already stored the version as
-- a `planner.shoot_schedule` row and passes its id here. Everything runs in the
-- caller's transaction, and no earlier version is overwritten:
--
-- - the version becomes `confirmed`, with `confirmed_at` set to the given time
--   and `based_on_shoot_schedule_id` naming the version it replaced. Its
--   schedule columns are not touched, so the plan gets exactly what the card or
--   the form showed;
-- - a new `planner.shoot_schedule_location` row pairs that version with a
--   location and becomes `current` through
--   `planner.set_current_shoot_schedule_location`. The old pairing becomes
--   `previous` and stays as history, so `restore_shoot_schedule_location` can
--   bring it back.
--
-- What happens to the location depends on the change. The place changed when
-- the locality, the borough (`sublocality`), the neighborhood, or the landmark
-- differs; the borough and neighborhood are compared ignoring case, so a
-- move from Brooklyn to Queens counts as a new place and a restated
-- "brooklyn" does not.
--
-- - If the place changed and the version names a landmark
--   (`poi_id` is set), the landmark is the location. A `planner.shoot_location`
--   row that points at the landmark's `caches.poi` row is added, the new
--   pairing is stamped approved with it, and the plan becomes `approved`. The
--   user already chose that place, and a landmark plan has only one place to
--   scout, so sending the plan back to `location_scouting` would show an
--   earlier stage than the plan has reached.
-- - If the place changed and the version names no landmark, the earlier
--   location no longer fits. The new pairing has no location and the plan goes
--   to `location_scouting`, so the user scouts again.
-- - If only the date, time, or subject changed and the earlier location was
--   approved, the new pairing keeps that location and its approval time, and
--   the plan stays `approved`.
-- - If no location was approved yet (the plan was scouting or had cards
--   waiting), the new pairing has no location and the plan goes to
--   `location_scouting`, because the cards belong to the earlier pairing.
--
-- The plan stage never goes back to `shoot_schedule`.
--
-- Zero rows come back when the version is not a version of this plan, the plan
-- has no current pairing, or the plan's current schedule is not `confirmed`
-- (there is no confirmed schedule to change). The callers check the version's
-- own state first, so each reports zero rows its own way: the approval is
-- rejected, and the insert raises an error so its new row is rolled back. This
-- function is `plpgsql` because it needs the ids it just generated for the next
-- insert.
--
-- Argument names start with `_` so a bare name such as `plan_id` is the column.

DROP FUNCTION IF EXISTS planner.make_shoot_schedule_version_current(
    uuid, uuid, timestamp with time zone
);

CREATE FUNCTION planner.make_shoot_schedule_version_current(
    _plan_id           uuid,
    _shoot_schedule_id uuid,
    _confirmed_at      timestamp with time zone
)
RETURNS SETOF planner.plans_with_current_pairing
LANGUAGE plpgsql
AS $$
DECLARE
    new_schedule             planner.shoot_schedule;
    old_pairing              planner.shoot_schedule_location;
    old_schedule             planner.shoot_schedule;
    place_changed            boolean;
    keeps_approved_location  boolean;
    approved_location_id     uuid;
    new_pairing_id           uuid;
BEGIN
    SELECT * INTO new_schedule
    FROM planner.shoot_schedule
    WHERE planner.shoot_schedule.shoot_schedule_id = _shoot_schedule_id
      AND planner.shoot_schedule.plan_id = _plan_id;
    IF NOT FOUND THEN
        RETURN;
    END IF;

    SELECT * INTO old_pairing
    FROM planner.shoot_schedule_location
    WHERE planner.shoot_schedule_location.plan_id = _plan_id
      AND planner.shoot_schedule_location.plan_association = 'current';
    IF NOT FOUND THEN
        RETURN;
    END IF;

    SELECT * INTO old_schedule
    FROM planner.shoot_schedule
    WHERE planner.shoot_schedule.shoot_schedule_id = old_pairing.shoot_schedule_id;
    IF old_schedule.shoot_schedule_status <> 'confirmed' THEN
        RETURN;
    END IF;

    place_changed := old_schedule.locality_id IS DISTINCT FROM new_schedule.locality_id
        OR lower(old_schedule.sublocality) IS DISTINCT FROM lower(new_schedule.sublocality)
        OR lower(old_schedule.neighborhood) IS DISTINCT FROM lower(new_schedule.neighborhood)
        OR old_schedule.poi_id IS DISTINCT FROM new_schedule.poi_id;
    keeps_approved_location := NOT place_changed
        AND old_pairing.approved_at IS NOT NULL;

    IF keeps_approved_location THEN
        approved_location_id := old_pairing.shoot_location_id;
    ELSIF new_schedule.poi_id IS NOT NULL THEN
        -- `fk_shoot_schedule_poi` guarantees the landmark row exists, so the
        -- location can point at it without reading it first.
        INSERT INTO planner.shoot_location (
            plan_id,
            poi_id,
            created_at
        )
        VALUES (
            _plan_id,
            new_schedule.poi_id,
            _confirmed_at
        )
        RETURNING planner.shoot_location.shoot_location_id INTO approved_location_id;
    END IF;

    UPDATE planner.shoot_schedule
    SET
        shoot_schedule_status = 'confirmed',
        confirmed_at = _confirmed_at,
        based_on_shoot_schedule_id = old_schedule.shoot_schedule_id
    WHERE planner.shoot_schedule.shoot_schedule_id = new_schedule.shoot_schedule_id;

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
        new_schedule.shoot_schedule_id,
        approved_location_id,
        'previous',
        CASE
            WHEN keeps_approved_location THEN old_pairing.approved_at
            WHEN approved_location_id IS NOT NULL THEN _confirmed_at
        END,
        _confirmed_at
    )
    RETURNING planner.shoot_schedule_location.shoot_schedule_location_id INTO new_pairing_id;

    PERFORM planner.set_current_shoot_schedule_location(
        _plan_id => _plan_id,
        _shoot_schedule_location_id => new_pairing_id
    );

    UPDATE planner.plan
    SET plan_status = CASE
        WHEN approved_location_id IS NOT NULL THEN 'approved'
        ELSE 'location_scouting'
    END
    WHERE planner.plan.plan_id = _plan_id;

    RETURN QUERY
    SELECT *
    FROM planner.plans_with_current_pairing
    WHERE planner.plans_with_current_pairing.plan_id = _plan_id;
END;
$$;
