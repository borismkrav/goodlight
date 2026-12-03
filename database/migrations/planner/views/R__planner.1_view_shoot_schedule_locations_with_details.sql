-- Create the view `planner.shoot_schedule_locations_with_details`.
--
-- One row per pairing of a plan, current and previous, with the schedule and
-- location columns joined in. The plan's history list reads it, and a restore
-- picks a row from it.
--
-- `stage` is the plan stage the pairing belongs to, derived from what the
-- pairing holds, because the stage is not stored per pairing:
--
-- - `approved` when the user approved its location;
-- - `draft_submitted` when the plan has location cards for its place but no
--   approval (cards belong to sessions, and a card fits a pairing when the
--   locality, borough, neighborhood, and landmark it was scouted for are the
--   pairing's schedule's; the borough and neighborhood are compared ignoring
--   case);
-- - `location_scouting` otherwise: its schedule is confirmed and scouting has
--   not produced cards yet, or its location is still waiting for a decision.
--
-- The screen uses it to keep showing the last confirmed version while the user
-- edits the schedule, and `planner.stage_for_shoot_schedule_location` reads it
-- to put the plan back at the right stage after a discard or a restore.
--
-- The schedule comes from `planner.shoot_schedules`, the view that turns the
-- schedule columns into one `shoot_schedule` JSON object, so this view does
-- not build that object a second time. The location comes from
-- `planner.shoot_locations`, the view that joins the place's name,
-- coordinates, and photo from `caches.poi`, for the same reason.
--
-- This is a repeatable script, so it is edited in place. Its name starts with
-- `1_` so Flyway runs it after the `0_` views it reads (`planner.shoot_schedules` and `planner.shoot_locations`) and
-- before the stored functions that return its row type: repeatable scripts
-- run in alphabetical order, and a digit sorts before every letter.

CREATE OR REPLACE VIEW planner.shoot_schedule_locations_with_details AS
SELECT
    pairing.shoot_schedule_location_id,
    pairing.plan_id,
    pairing.plan_association,
    pairing.approved_at                          AS location_approved_at,
    CASE
        WHEN pairing.approved_at IS NOT NULL THEN 'approved'
        WHEN EXISTS (
            SELECT 1
            FROM planner.location_option
            WHERE planner.location_option.plan_id = pairing.plan_id
              AND planner.location_option.scouted_for_locality_id IS NOT DISTINCT FROM pairing_schedule.locality_id
              AND lower(planner.location_option.scouted_for_sublocality) IS NOT DISTINCT FROM lower(pairing_schedule.sublocality)
              AND lower(planner.location_option.scouted_for_neighborhood) IS NOT DISTINCT FROM lower(pairing_schedule.neighborhood)
              AND planner.location_option.scouted_for_poi_id IS NOT DISTINCT FROM pairing_schedule.poi_id
        ) THEN 'draft_submitted'
        ELSE 'location_scouting'
    END                                          AS stage,
    pairing.created_at,
    pairing_schedule.shoot_schedule_id,
    pairing_schedule.shoot_schedule_status,
    pairing_schedule.shoot_schedule,
    pairing_schedule.locality_id,
    pairing_schedule.poi_id,
    pairing_schedule.confirmed_at                AS schedule_confirmed_at,
    pairing_schedule.based_on_shoot_schedule_id,
    CASE
        WHEN pairing_location.shoot_location_id IS NULL THEN NULL
        ELSE to_jsonb(pairing_location)
    END                                          AS shoot_location
FROM planner.shoot_schedule_location AS pairing
JOIN planner.shoot_schedules AS pairing_schedule
    ON pairing_schedule.shoot_schedule_id = pairing.shoot_schedule_id
LEFT JOIN planner.shoot_locations AS pairing_location
    ON pairing_location.shoot_location_id = pairing.shoot_location_id;
