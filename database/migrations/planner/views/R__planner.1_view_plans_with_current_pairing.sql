-- Create the view `planner.plans_with_current_pairing`.
--
-- One row per plan: every `planner.plan` column plus the schedule, pairing, and
-- location columns of the plan's `current` pairing. The plan stored functions
-- return this row type, so the application reads one row per plan, shaped like
-- the `Plan` model. A new plan always gets its first schedule and `current`
-- pairing in `planner.insert_plan`, so the joins never drop a plan.
--
-- `is_past` is true once the shoot is over, so the plans screen can hide past
-- plans and label them "Past". The shoot is over when the end of its window,
-- read as a clock time in the shoot city's timezone, is earlier than now:
--
-- - The schedule holds `shoot_date` as a `DATE` and `window_start_local` and
--   `window_end_local` as `TIME` columns with no timezone. The timezone is
--   the cached city's `timezone_name`, because a 6pm shoot in Tokyo ends at a
--   different instant than a 6pm shoot in Miami.
-- - A window whose `window_starts_next_day` is true starts on the day after
--   `shoot_date`. A window whose end is not after its start ends the day after
--   it starts. Both are the rule `backend/plan/shoot_window.py` uses, so a
--   shoot from 22:00 to 02:00 is not past at 23:00.
-- - A date with no end time is past once that day ends in the city.
-- - A plan with no date, or no city to give a timezone, is never past: there
--   is no instant to compare against.
--
-- `is_past` is computed here and not stored, because it changes with the clock
-- and not with any write. It uses Postgres `now()` (the start of the current
-- transaction) because a view takes no arguments, and every plan function
-- returns this row, so each one returns a current `is_past` without being
-- passed a time.
--
-- The schedule comes from `planner.shoot_schedules`, the view that turns the
-- schedule columns into one `shoot_schedule` JSON object, so this view does
-- not build that object a second time. The location comes from
-- `planner.shoot_locations`, the view that joins the place's name,
-- coordinates, and photo from `caches.poi`, for the same reason.
--
-- `place_formatted_address` is the full address of the landmark the current
-- schedule names (`caches.poi.formatted_address`), so the Overview can show
-- it before a location is approved. It is null when the schedule names no
-- landmark or the geocoder gave no address.
--
-- `custom_image_updated_at` is the `updated_at` of the plan's row in
-- `planner.plan_custom_image`, or null when the plan has no custom hero
-- picture. The application turns that time into the picture's URL. The view
-- carries only the time and never `image_bytes`, so reading a plan stays small;
-- the bytes are read by `planner.get_plan_custom_image`.
--
-- `city_photo_url` and `place_photo_url` are the two photos the plan's hero can
-- show, so the plans list, a plan's page, and every edit that returns a plan
-- get them from the same query and no caller looks them up plan by plan. The
-- city photo is the stored photo of the cached city. The place photo is the
-- landmark's photo for a landmark plan, and otherwise the approved location's
-- photo. These are the stored values, whatever their age, so the same photo
-- shows on every visit until a new lookup replaces it. Before the schedule is
-- confirmed (`plan_status` is `shoot_schedule`) the screen is a session with no
-- hero, so both are null then.
--
-- `description_json`, `description_text`, `city_photo_url`, `place_photo_url` and
-- `description_revision` are last because `CREATE OR REPLACE VIEW` can add a column only at the end,
-- and the functions that return this row type keep working without the view
-- being dropped.
--
-- This is a repeatable script, so it is edited in place. Its name starts with
-- `1_` so Flyway runs it after the `0_` views it reads
-- (`planner.shoot_schedules` and `planner.shoot_locations`) and before the
-- stored functions that return its row type (`planner.get_plan`,
-- `planner.insert_plan`, and others): repeatable scripts run in alphabetical
-- order, and a digit sorts before every letter.

CREATE OR REPLACE VIEW planner.plans_with_current_pairing AS
SELECT
    planner.plan.plan_id,
    planner.plan.person_id,
    planner.plan.created_at,
    planner.plan.user_request,
    planner.plan.plan_name,
    planner.plan.plan_status,
    planner.plan.failure_reason,
    planner.plan.is_archived,
    planner.plan.photo_display_mode,
    planner.plan.ripple_shots,
    planner.plan_custom_image.updated_at         AS custom_image_updated_at,
    current_pairing.shoot_schedule_location_id,
    current_pairing.location_search_in_progress,
    current_pairing.scouting_failure_reason,
    current_pairing.approved_at                  AS location_approved_at,
    current_schedule.shoot_schedule_id,
    current_schedule.shoot_schedule_status,
    current_schedule.shoot_schedule,
    current_schedule.locality_id,
    current_schedule.poi_id,
    schedule_poi.formatted_address               AS place_formatted_address,
    current_schedule.schedule_follow_ups_asked,
    current_schedule.failure_reason              AS schedule_failure_reason,
    current_schedule.confirmed_at                AS schedule_confirmed_at,
    current_schedule.based_on_shoot_schedule_id,
    CASE
        WHEN current_location.shoot_location_id IS NULL THEN NULL
        ELSE to_jsonb(current_location)
    END                                          AS shoot_location,
    COALESCE(
        shoot_window_end.shoot_window_end_local AT TIME ZONE shoot_locality.timezone_name < now(),
        FALSE
    )                                            AS is_past,
    planner.plan.description_json,
    planner.plan.description_text,
    CASE
        WHEN planner.plan.plan_status = 'shoot_schedule' THEN NULL
        ELSE shoot_locality.photo_url
    END                                          AS city_photo_url,
    CASE
        WHEN planner.plan.plan_status = 'shoot_schedule' THEN NULL
        ELSE COALESCE(schedule_poi.photo_url, current_location.photo_url)
    END                                          AS place_photo_url,
    planner.plan.description_revision
FROM planner.plan
JOIN planner.shoot_schedule_location AS current_pairing
    ON current_pairing.plan_id = planner.plan.plan_id
   AND current_pairing.plan_association = 'current'
JOIN planner.shoot_schedules AS current_schedule
    ON current_schedule.shoot_schedule_id = current_pairing.shoot_schedule_id
LEFT JOIN planner.shoot_locations AS current_location
    ON current_location.shoot_location_id = current_pairing.shoot_location_id
LEFT JOIN planner.plan_custom_image
    ON planner.plan_custom_image.plan_id = planner.plan.plan_id
LEFT JOIN caches.locality AS shoot_locality
    ON shoot_locality.locality_id = current_schedule.locality_id
LEFT JOIN caches.poi AS schedule_poi
    ON schedule_poi.poi_id = current_schedule.poi_id
-- The local date and time the shoot ends, with no timezone yet. Null when the
-- plan has no date or no city, which makes `is_past` false.
CROSS JOIN LATERAL (
    SELECT
        CASE
            WHEN current_schedule.shoot_date IS NULL OR shoot_locality.timezone_name IS NULL
                THEN NULL
            WHEN current_schedule.window_end_local IS NULL
                THEN (current_schedule.shoot_date + 1)::timestamp
            ELSE (
                current_schedule.shoot_date
                + CASE WHEN current_schedule.window_starts_next_day THEN 1 ELSE 0 END
                + CASE
                    WHEN current_schedule.window_end_local <= current_schedule.window_start_local
                        THEN 1
                    ELSE 0
                END
            ) + current_schedule.window_end_local
        END AS shoot_window_end_local
) AS shoot_window_end;
