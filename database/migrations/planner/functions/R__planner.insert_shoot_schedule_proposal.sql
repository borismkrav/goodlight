-- `planner.insert_shoot_schedule_proposal`: store a schedule change Claude
-- proposed in a session, and return it.
--
-- `PlanService.propose_schedule_change` calls this through
-- `DbService.call_sp_one` when the `propose_schedule_change` tool succeeds.
-- A proposal is a `planner.shoot_schedule` row with status `proposed`: the
-- complete schedule the user will get on approval, already a version of the
-- plan but not paired with a location. Nothing the plan shows changes until the
-- user presses Approve on the card, which calls
-- `planner.approve_shoot_schedule_proposal`. That function turns this same row
-- into the confirmed version, so the schedule is never copied.
--
-- `_proposed_in_session_id` is the session that shows the card. The schedule column
-- arguments (`_subject` through `_sun_window_end_offset_from`) are the
-- schedule with the change applied. The Python side spreads its `ShootSchedule` into them with
-- `build_shoot_schedule_column_arguments`. `_locality_id` and `_poi_id` are
-- the cached place it points at, already resolved.
--
-- The row comes back from `planner.shoot_schedules`, so it carries the schedule
-- as one `shoot_schedule` JSON object, the same as every other schedule read.
-- This function is `plpgsql` because it needs the id it just generated to read
-- that view row. Argument names start with `_` so a name such as `_plan_id` is
-- the argument and `plan_id` is the column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.insert_shoot_schedule_proposal(
    uuid, jsonb, text, text, timestamp with time zone
);

DROP FUNCTION IF EXISTS planner.insert_shoot_schedule_proposal(
    uuid, uuid,
    text, text, text, text, text, date, integer, text, text, time, time, text,
    text, text, timestamp with time zone
);

DROP FUNCTION IF EXISTS planner.insert_shoot_schedule_proposal(
    uuid, uuid,
    text, text, text, text, text, text, text, date, integer, text, text, time, time, text,
    text, text, timestamp with time zone
);

DROP FUNCTION IF EXISTS planner.insert_shoot_schedule_proposal(
    uuid, uuid,
    text, text, text, text, text, text, text, date, integer, text, text, time, time, text,
    text, integer, integer,
    text, text, timestamp with time zone
);

DROP FUNCTION IF EXISTS planner.insert_shoot_schedule_proposal(
    uuid, uuid,
    text, text, text, text, text, text, text, date, integer, text, text, time, time, text,
    text, integer, integer, text,
    text, text, timestamp with time zone
);

DROP FUNCTION IF EXISTS planner.insert_shoot_schedule_proposal(
    uuid, uuid, text, text, text, text, text, text, text, date, integer, text, text, time, time, text, text, integer, integer, text, text, text, timestamp with time zone
);

CREATE FUNCTION planner.insert_shoot_schedule_proposal(
    _plan_id                     uuid,
    _proposed_in_session_id         uuid,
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
    _created_at                  timestamp with time zone
)
RETURNS SETOF planner.shoot_schedules
LANGUAGE plpgsql
AS $$
DECLARE
    proposed_schedule_id uuid;
BEGIN
    INSERT INTO planner.shoot_schedule (
        plan_id,
        shoot_schedule_status,
        subject,
        place_name,
        neighborhood,
        sublocality,
        locality,
        administrative_area_level_1,
        country,
        shoot_date,
        relative_day_offset_days,
        relative_day_weekday,
        relative_day_occurrence,
        window_start_local,
        window_end_local,
        window_starts_next_day,
        time_of_day,
        sun_window_event,
        sun_window_start_offset_minutes,
        sun_window_end_offset_minutes,
        sun_window_end_offset_from,
        locality_id,
        poi_id,
        proposed_in_session_id,
        created_at
    )
    VALUES (
        _plan_id,
        'proposed',
        _subject,
        _place_name,
        _neighborhood,
        _sublocality,
        _locality,
        _administrative_area_level_1,
        _country,
        _shoot_date,
        _relative_day_offset_days,
        _relative_day_weekday,
        _relative_day_occurrence,
        _window_start_local,
        _window_end_local,
        _window_starts_next_day,
        _time_of_day,
        _sun_window_event,
        _sun_window_start_offset_minutes,
        _sun_window_end_offset_minutes,
        _sun_window_end_offset_from,
        _locality_id,
        _poi_id,
        _proposed_in_session_id,
        _created_at
    )
    RETURNING planner.shoot_schedule.shoot_schedule_id INTO proposed_schedule_id;

    RETURN QUERY
    SELECT *
    FROM planner.shoot_schedules
    WHERE planner.shoot_schedules.shoot_schedule_id = proposed_schedule_id;
END;
$$;
