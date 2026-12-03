-- `planner.find_plans`: return the first plans of one person that match the
-- filters, each with the exact number of plans that match in all.
--
-- `PlanService.find_plans` calls this through `DbService.call_sp_many` for the
-- agent's `find_plans` tool, which answers questions about all of a person's
-- plans at once ("how many shoots are coming up", "which plans have no date").
-- Filtering, sorting, and counting happen here and not in Python, so a person
-- with hundreds of plans costs one query that returns at most `_result_limit`
-- slim rows, with no sessions, photos, or schedule JSON.
--
-- The plan columns come from `planner.plans_with_current_pairing` (the plan and
-- its `current` schedule, location, and `is_past`). The date, window, city,
-- country, and subject are read from `planner.shoot_schedule` through the
-- view's `shoot_schedule_id`, because the view carries them only inside its
-- `shoot_schedule` JSON, and a filter on a typed column needs no cast.
--
-- Every filter argument is nullable, and null keeps every plan:
--
-- - `_shoot_date_from` and `_shoot_date_to` keep plans whose shoot date is in
--   that range, both ends included. A plan with no date is left out when either
--   is set, because it is not inside any range.
-- - `_has_shoot_date` keeps plans with a shoot date (true) or without (false).
-- - `_is_past` keeps plans whose shoot is over (true) or not over (false). The
--   view computes `is_past` from the clock, so it is read here and not stored.
-- - `_include_archived` is false to leave out archived plans. It is never null:
--   the application always sends true or false.
-- - `_plan_statuses` and `_shoot_schedule_statuses` keep plans whose stage, or
--   whose current schedule step, is in the list.
-- - `_has_approved_location` keeps plans whose location the person approved
--   (true) or has not (false).
-- - `_locality` and `_country` match the whole name, ignoring capital letters.
-- - `_subject_contains` and `_plan_name_contains` match text inside the value,
--   ignoring capital letters. `position` is used and not `LIKE`, so a `%` or an
--   `_` in the text is read as itself.
-- - `_created_from` and `_created_to` keep plans created on those UTC days,
--   both ends included.
--
-- `_sort_order` is `earliest_shoot_first`, `latest_shoot_first`, or
-- `newest_created_first`. In both shoot orders a plan with no date comes last.
-- Ties go to the earlier start time, then the newest `created_at`, then
-- `plan_id`, so the order is the same on every call.
--
-- `total_matching_count` is `COUNT(*) OVER ()`: the number of rows that pass the
-- filters before `LIMIT` cuts the list, repeated on every row. A null
-- `_result_limit` returns every match, which `planner.list_plan_counts_by_group`
-- uses. `_person_id` and the other arguments start with `_` so Postgres does not
-- read them as columns of the same name.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Flyway runs
-- repeatable scripts in alphabetical order, and `R__planner.list_plan_counts_by_group.sql`
-- calls this function, so that file's name must sort after this one.

DROP FUNCTION IF EXISTS planner.find_plans(
    uuid, date, date, boolean, boolean, boolean, text[], text[], boolean,
    text, text, text, text, date, date, text, integer
);

CREATE FUNCTION planner.find_plans(
    _person_id uuid,
    _shoot_date_from date,
    _shoot_date_to date,
    _has_shoot_date boolean,
    _is_past boolean,
    _include_archived boolean,
    _plan_statuses text[],
    _shoot_schedule_statuses text[],
    _has_approved_location boolean,
    _locality text,
    _country text,
    _subject_contains text,
    _plan_name_contains text,
    _created_from date,
    _created_to date,
    _sort_order text,
    _result_limit integer
)
RETURNS TABLE (
    plan_id                uuid,
    plan_name              text,
    plan_status            text,
    shoot_schedule_status  text,
    subject                text,
    shoot_date             date,
    window_start_local     time,
    window_end_local       time,
    window_starts_next_day boolean,
    locality               text,
    country                text,
    is_past                boolean,
    is_archived            boolean,
    has_approved_location  boolean,
    approved_location_name text,
    created_at             timestamp with time zone,
    total_matching_count   bigint
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        matching_plan.plan_id,
        matching_plan.plan_name::text,
        matching_plan.plan_status::text,
        matching_plan.shoot_schedule_status::text,
        current_schedule.subject,
        current_schedule.shoot_date,
        current_schedule.window_start_local,
        current_schedule.window_end_local,
        current_schedule.window_starts_next_day,
        current_schedule.locality,
        current_schedule.country,
        matching_plan.is_past,
        matching_plan.is_archived,
        matching_plan.location_approved_at IS NOT NULL,
        CASE
            WHEN matching_plan.location_approved_at IS NOT NULL
                THEN matching_plan.shoot_location ->> 'location_name'
        END,
        matching_plan.created_at,
        COUNT(*) OVER ()
    FROM planner.plans_with_current_pairing AS matching_plan
    JOIN planner.shoot_schedule AS current_schedule
        ON current_schedule.shoot_schedule_id = matching_plan.shoot_schedule_id
    WHERE matching_plan.person_id = _person_id
      AND (_shoot_date_from IS NULL
           OR current_schedule.shoot_date >= _shoot_date_from)
      AND (_shoot_date_to IS NULL
           OR current_schedule.shoot_date <= _shoot_date_to)
      AND (_has_shoot_date IS NULL
           OR (current_schedule.shoot_date IS NOT NULL) = _has_shoot_date)
      AND (_is_past IS NULL
           OR matching_plan.is_past = _is_past)
      AND (_include_archived
           OR NOT matching_plan.is_archived)
      AND (_plan_statuses IS NULL
           OR matching_plan.plan_status = ANY (_plan_statuses))
      AND (_shoot_schedule_statuses IS NULL
           OR matching_plan.shoot_schedule_status = ANY (_shoot_schedule_statuses))
      AND (_has_approved_location IS NULL
           OR (matching_plan.location_approved_at IS NOT NULL) = _has_approved_location)
      AND (_locality IS NULL
           OR lower(current_schedule.locality) = lower(_locality))
      AND (_country IS NULL
           OR lower(current_schedule.country) = lower(_country))
      AND (_subject_contains IS NULL
           OR position(lower(_subject_contains) IN lower(current_schedule.subject)) > 0)
      AND (_plan_name_contains IS NULL
           OR position(lower(_plan_name_contains) IN lower(matching_plan.plan_name)) > 0)
      AND (_created_from IS NULL
           OR (matching_plan.created_at AT TIME ZONE 'UTC')::date >= _created_from)
      AND (_created_to IS NULL
           OR (matching_plan.created_at AT TIME ZONE 'UTC')::date <= _created_to)
    ORDER BY
        CASE WHEN _sort_order = 'earliest_shoot_first'
            THEN current_schedule.shoot_date END ASC NULLS LAST,
        CASE WHEN _sort_order = 'latest_shoot_first'
            THEN current_schedule.shoot_date END DESC NULLS LAST,
        CASE WHEN _sort_order = 'newest_created_first'
            THEN matching_plan.created_at END DESC,
        current_schedule.window_starts_next_day ASC,
        current_schedule.window_start_local ASC NULLS LAST,
        matching_plan.created_at DESC,
        matching_plan.plan_id DESC
    LIMIT _result_limit;
$$;
