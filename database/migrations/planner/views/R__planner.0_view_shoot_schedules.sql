-- Create the view `planner.shoot_schedules`.
--
-- One row per `planner.shoot_schedule` row: every column of the table, plus
-- `shoot_schedule`, the schedule columns put back together as one JSON object
-- shaped like the application's `ShootSchedule` model. The table stores each
-- schedule field as its own column so the database can sort and compare them,
-- and the application reads the schedule as one object. This view is the one
-- place that turns the columns into that object. Every view and stored
-- function that returns a schedule to the application reads it from here, so
-- a new schedule field is added to the JSON in this file only.
--
-- - Each key has the name of its column, and a `DATE` or `TIME` becomes ISO
--   text (`2026-12-24`, `16:00:00`), which is what
--   `ShootSchedule.model_dump(mode="json")` writes and what the application
--   reads back.
-- - `relative_day` is an object built from the three `relative_day_` columns,
--   or null when all three are null.
-- - `sun_window` is an object built from the four `sun_window_` columns, or
--   null when the window does not follow the sun. The constraint
--   `ck_shoot_schedule_sun_window` keeps the four all set or all null.
-- - `shoot_schedule` is null when every schedule column is null. That is a
--   version before extraction has stored anything, and the application reads
--   it as "no schedule yet", the same as an empty `ShootSchedule`.
--
-- This is a repeatable script, so it is edited in place. Its name starts with
-- `0_` so Flyway runs it before the stored functions that return its row
-- type: repeatable scripts run in alphabetical order, and `0` sorts before
-- every letter.

CREATE OR REPLACE VIEW planner.shoot_schedules AS
SELECT
    planner.shoot_schedule.*,
    CASE
        WHEN num_nonnulls(
            planner.shoot_schedule.subject,
            planner.shoot_schedule.place_name,
            planner.shoot_schedule.neighborhood,
            planner.shoot_schedule.sublocality,
            planner.shoot_schedule.locality,
            planner.shoot_schedule.administrative_area_level_1,
            planner.shoot_schedule.country,
            planner.shoot_schedule.shoot_date,
            planner.shoot_schedule.relative_day_offset_days,
            planner.shoot_schedule.relative_day_weekday,
            planner.shoot_schedule.relative_day_occurrence,
            planner.shoot_schedule.window_start_local,
            planner.shoot_schedule.window_end_local,
            planner.shoot_schedule.time_of_day,
            planner.shoot_schedule.sun_window_event
        ) = 0 THEN NULL
        ELSE jsonb_build_object(
            'subject', planner.shoot_schedule.subject,
            'place_name', planner.shoot_schedule.place_name,
            'neighborhood', planner.shoot_schedule.neighborhood,
            'sublocality', planner.shoot_schedule.sublocality,
            'locality', planner.shoot_schedule.locality,
            'administrative_area_level_1', planner.shoot_schedule.administrative_area_level_1,
            'country', planner.shoot_schedule.country,
            'shoot_date', planner.shoot_schedule.shoot_date,
            'relative_day', relative_day.relative_day,
            'window_start_local', planner.shoot_schedule.window_start_local,
            'window_end_local', planner.shoot_schedule.window_end_local,
            'window_starts_next_day', planner.shoot_schedule.window_starts_next_day,
            'time_of_day', planner.shoot_schedule.time_of_day,
            'sun_window', sun_window.sun_window
        )
    END AS shoot_schedule
FROM planner.shoot_schedule
-- The `relative_day` object, or null when the user named no relative day.
CROSS JOIN LATERAL (
    SELECT
        CASE
            WHEN num_nonnulls(
                planner.shoot_schedule.relative_day_offset_days,
                planner.shoot_schedule.relative_day_weekday,
                planner.shoot_schedule.relative_day_occurrence
            ) = 0 THEN NULL
            ELSE jsonb_build_object(
                'offset_days', planner.shoot_schedule.relative_day_offset_days,
                'weekday', planner.shoot_schedule.relative_day_weekday,
                'occurrence', planner.shoot_schedule.relative_day_occurrence
            )
        END AS relative_day
) AS relative_day
-- The `sun_window` object, or null when the window does not follow the sun.
CROSS JOIN LATERAL (
    SELECT
        CASE
            WHEN planner.shoot_schedule.sun_window_event IS NULL THEN NULL
            ELSE jsonb_build_object(
                'sun_event', planner.shoot_schedule.sun_window_event,
                'start_offset_minutes', planner.shoot_schedule.sun_window_start_offset_minutes,
                'end_offset_minutes', planner.shoot_schedule.sun_window_end_offset_minutes,
                'end_offset_from', planner.shoot_schedule.sun_window_end_offset_from
            )
        END AS sun_window
) AS sun_window;
