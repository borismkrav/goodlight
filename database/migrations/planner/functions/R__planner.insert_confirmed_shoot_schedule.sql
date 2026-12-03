-- `planner.insert_confirmed_shoot_schedule`: store a schedule the person edited
-- on the Overview tab as the plan's new confirmed version, and return the plan.
--
-- `PlanService.edit_shoot_schedule` calls this through `DbService.call_sp_one`
-- after it has merged the change onto the current schedule and checked it. The
-- person pressing Save is the approval, so there is no `proposed` step: the
-- schedule columns are inserted as a `planner.shoot_schedule` row that is
-- already `confirmed`, with no `proposed_in_session_id` because no session showed a
-- card. `ck_shoot_schedule_proposal_place` applies to `proposed` rows only, so a
-- `confirmed` row without a session is allowed.
--
-- The row is then handed to `planner.make_shoot_schedule_version_current`,
-- which pairs it with a location, makes the pairing current, and sets the plan
-- stage, the same way an approved proposal ends. The earlier version stays as
-- history. Only the subject, the date, and the time change here, so the
-- approved location and the `approved` stage are kept.
--
-- The shared function returns zero rows when the plan's current schedule is not
-- `confirmed`. This function then raises an error, so Postgres rolls back the
-- row it just inserted and no schedule version is left without a pairing. The
-- Python side already refuses that case, so the error means a bug, not a user
-- mistake.
--
-- The schedule column arguments (`_subject` through
-- `_sun_window_end_offset_from`) are the schedule with the change applied.
-- The Python side spreads its `ShootSchedule` into them with
-- `build_shoot_schedule_column_arguments`. `_locality_id` and `_poi_id` are the
-- cached place it points at, already resolved.
--
-- This function is `plpgsql` because it needs the id it just generated for the
-- next call. Argument names start with `_` so a name such as `_plan_id` is the
-- argument and `plan_id` is the column.

DROP FUNCTION IF EXISTS planner.insert_confirmed_shoot_schedule(
    uuid,
    text, text, text, text, text, text, text, date, integer, text, text, time, time, text,
    text, integer, integer, text,
    text, text, timestamp with time zone
);

DROP FUNCTION IF EXISTS planner.insert_confirmed_shoot_schedule(
    uuid, text, text, text, text, text, text, text, date, integer, text, text, time, time, text, text, integer, integer, text, text, text, timestamp with time zone
);

CREATE FUNCTION planner.insert_confirmed_shoot_schedule(
    _plan_id                     uuid,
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
    _confirmed_at                timestamp with time zone
)
RETURNS SETOF planner.plans_with_current_pairing
LANGUAGE plpgsql
AS $$
DECLARE
    confirmed_schedule_id uuid;
    updated_plan_found    boolean := false;
    updated_plan          planner.plans_with_current_pairing;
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
        confirmed_at,
        created_at
    )
    VALUES (
        _plan_id,
        'confirmed',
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
        _confirmed_at,
        _confirmed_at
    )
    RETURNING planner.shoot_schedule.shoot_schedule_id INTO confirmed_schedule_id;

    FOR updated_plan IN
        SELECT *
        FROM planner.make_shoot_schedule_version_current(
            _plan_id => _plan_id,
            _shoot_schedule_id => confirmed_schedule_id,
            _confirmed_at => _confirmed_at
        )
    LOOP
        updated_plan_found := true;
        RETURN NEXT updated_plan;
    END LOOP;

    IF NOT updated_plan_found THEN
        RAISE EXCEPTION 'plan % has no confirmed schedule to change', _plan_id;
    END IF;
END;
$$;
