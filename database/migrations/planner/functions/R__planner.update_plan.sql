-- `planner.update_plan`: overwrite the run fields of one plan and return it.
--
-- `PlanService._update_plan` calls this through
-- `DbService.call_sp_one_or_none` after schedule extraction, a failure, location
-- cards, or a location approval. One call writes the three rows that make up a plan's
-- current state, in one transaction:
--
-- - `planner.plan`: `_plan_status` (the stage), `_failure_reason`, and
--   `_plan_name`;
-- - the plan's current `planner.shoot_schedule`: `_shoot_schedule_status`
--   (where that version is in its own workflow), one argument per schedule
--   column (`_subject` through `_sun_window_end_offset_from`, null for a
--   detail the user has not stated), `_locality_id` and `_poi_id` (the cached place), the follow-up
--   count, `_schedule_failure_reason`, and `_schedule_confirmed_at`. The
--   Python side spreads its `ShootSchedule` into those arguments with
--   `build_shoot_schedule_column_arguments`;
-- - the plan's current `planner.shoot_schedule_location`: `_shoot_location_id`,
--   `_location_approved_at`, `_location_search_in_progress`, and
--   `_scouting_failure_reason`.
--
-- Status `gathering_schedule` on the schedule means the user still has to
-- answer the question Claude stored in `planner.message`.
-- `plan_id`, `created_at`, and `user_request` are never changed: the first
-- is the key and the other two describe the original request. `plan_name`
-- is written only while the stored title is still the insert default
-- `Untitled`, which is when schedule extraction sends the title Claude
-- chose. A title the person already set, including one saved while a slow
-- extraction or card search held an older copy of the plan, is left as it
-- is. Zero rows come back when the id is unknown,
-- which the Python side reports as `PlanNotFound`.
--
-- This function only edits the current schedule and pairing. Adding a new
-- schedule version, or switching which pairing is current, goes through the
-- functions for those steps, never through this one.
--
-- Argument names start with `_` so a name such as `_plan_status` is the
-- argument and `plan_status` is the column. Postgres treats a bare name as
-- the column when both exist, and `SET plan_status = plan_status`
-- would write the column onto itself.
--
-- The statements run one after another and each sees the writes of the one
-- before, so the final `SELECT` reads the updated rows.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. To
-- change the function, edit this file; do not add a new versioned script.
--
-- The DROP lines come first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS planner.update_plan(
    uuid, text, integer, integer, jsonb, text, jsonb, text, text, integer, text
);

DROP FUNCTION IF EXISTS planner.update_plan(
    uuid, text, integer, integer, jsonb, text, jsonb, text, text, integer, text, boolean
);

DROP FUNCTION IF EXISTS planner.update_plan(
    uuid, text, integer, integer, jsonb, text, text,
    text, jsonb, text, text, integer, text, timestamp with time zone,
    uuid, timestamp with time zone, boolean, text
);

DROP FUNCTION IF EXISTS planner.update_plan(
    uuid, text, text, text,
    text, jsonb, text, text, integer, text, timestamp with time zone,
    uuid, timestamp with time zone, boolean, text
);

DROP FUNCTION IF EXISTS planner.update_plan(
    uuid, text, text, text,
    text, jsonb, text, text, integer, text, timestamp with time zone,
    uuid, timestamp with time zone, boolean, text
);

DROP FUNCTION IF EXISTS planner.update_plan(
    uuid, text, text, text, text,
    text, text, text, text, text, date, integer, text, text, time, time, text,
    text, text, integer, text, timestamp with time zone,
    uuid, timestamp with time zone, boolean, text
);

DROP FUNCTION IF EXISTS planner.update_plan(
    uuid, text, text, text, text,
    text, text, text, text, text, text, text, date, integer, text, text, time, time, text,
    text, text, integer, text, timestamp with time zone,
    uuid, timestamp with time zone, boolean, text
);

DROP FUNCTION IF EXISTS planner.update_plan(
    uuid, text, text, text, text,
    text, text, text, text, text, text, text, date, integer, text, text, time, time, text,
    text, integer, integer,
    text, text, integer, text, timestamp with time zone,
    uuid, timestamp with time zone, boolean, text
);

DROP FUNCTION IF EXISTS planner.update_plan(
    uuid, text, text, text, text,
    text, text, text, text, text, text, text, date, integer, text, text, time, time, text,
    text, integer, integer, text,
    text, text, integer, text, timestamp with time zone,
    uuid, timestamp with time zone, boolean, text
);

DROP FUNCTION IF EXISTS planner.update_plan(
    uuid, text, text, text, text, text, text, text, text, text, text, text, date, integer, text, text, time, time, text, text, integer, integer, text, text, text, integer, text, timestamp with time zone, uuid, timestamp with time zone, boolean, text
);

CREATE FUNCTION planner.update_plan(
    _plan_id                     uuid,
    _plan_status                 text,
    _failure_reason              text,
    _plan_name                   text,
    _shoot_schedule_status       text,
    _subject                     text,
    _place_name                  text,
    _neighborhood                text,
    _sublocality                 text,
    _locality                    text,
    _administrative_area_level_1 text,
    _country                     text,
    _shoot_date                  date,
    _relative_day_offset_days    integer,
    _relative_day_weekday        text,
    _relative_day_occurrence     text,
    _window_start_local          time,
    _window_end_local            time,
    _window_starts_next_day      boolean,
    _time_of_day                 text,
    _sun_window_event            text,
    _sun_window_start_offset_minutes integer,
    _sun_window_end_offset_minutes   integer,
    _sun_window_end_offset_from      text,
    _locality_id                 text,
    _poi_id                      text,
    _schedule_follow_ups_asked   integer,
    _schedule_failure_reason     text,
    _schedule_confirmed_at       timestamp with time zone,
    _shoot_location_id           uuid,
    _location_approved_at        timestamp with time zone,
    _location_search_in_progress boolean,
    _scouting_failure_reason     text
)
RETURNS SETOF planner.plans_with_current_pairing
LANGUAGE sql
AS $$
    UPDATE planner.plan
    SET
        plan_status = _plan_status,
        failure_reason = _failure_reason,
        plan_name = CASE
            WHEN planner.plan.plan_name = 'Untitled' THEN _plan_name
            ELSE planner.plan.plan_name
        END
    WHERE planner.plan.plan_id = _plan_id;

    UPDATE planner.shoot_schedule
    SET
        shoot_schedule_status = _shoot_schedule_status,
        subject = _subject,
        place_name = _place_name,
        neighborhood = _neighborhood,
        sublocality = _sublocality,
        locality = _locality,
        administrative_area_level_1 = _administrative_area_level_1,
        country = _country,
        shoot_date = _shoot_date,
        relative_day_offset_days = _relative_day_offset_days,
        relative_day_weekday = _relative_day_weekday,
        relative_day_occurrence = _relative_day_occurrence,
        window_start_local = _window_start_local,
        window_end_local = _window_end_local,
        window_starts_next_day = _window_starts_next_day,
        time_of_day = _time_of_day,
        sun_window_event = _sun_window_event,
        sun_window_start_offset_minutes = _sun_window_start_offset_minutes,
        sun_window_end_offset_minutes = _sun_window_end_offset_minutes,
        sun_window_end_offset_from = _sun_window_end_offset_from,
        locality_id = _locality_id,
        poi_id = _poi_id,
        schedule_follow_ups_asked = _schedule_follow_ups_asked,
        failure_reason = _schedule_failure_reason,
        confirmed_at = _schedule_confirmed_at
    WHERE planner.shoot_schedule.shoot_schedule_id = (
        SELECT planner.shoot_schedule_location.shoot_schedule_id
        FROM planner.shoot_schedule_location
        WHERE planner.shoot_schedule_location.plan_id = _plan_id
          AND planner.shoot_schedule_location.plan_association = 'current'
    );

    UPDATE planner.shoot_schedule_location
    SET
        shoot_location_id = _shoot_location_id,
        approved_at = _location_approved_at,
        location_search_in_progress = _location_search_in_progress,
        scouting_failure_reason = _scouting_failure_reason
    WHERE planner.shoot_schedule_location.plan_id = _plan_id
      AND planner.shoot_schedule_location.plan_association = 'current';

    SELECT *
    FROM planner.plans_with_current_pairing
    WHERE planner.plans_with_current_pairing.plan_id = _plan_id;
$$;
