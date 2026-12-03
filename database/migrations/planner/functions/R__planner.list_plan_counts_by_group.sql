-- `planner.list_plan_counts_by_group`: return how many of one person's matching
-- plans fall in each group.
--
-- `PlanService.list_plan_counts_by_group` calls this through
-- `DbService.call_sp_many` for the agent's `find_plans` tool, when Claude sets
-- `group_by`. It answers "how many shoots per city" or "how many plans per
-- month" with a number per group, so Claude never tallies a long list of plans
-- itself.
--
-- The filters are the ones of `planner.find_plans`, and this function reads
-- that function's rows with no limit, so the WHERE clause lives in one place
-- and a filter added there reaches both functions. `_group_by` is
-- `plan_status`, `shoot_schedule_status`, `locality`, `country`, or
-- `shoot_month` (the shoot date as `YYYY-MM`). The application only sends one of
-- these values, because `PlanGroupBy` limits it. Another value would put every
-- plan in one group with a null `group_value`.
--
-- A plan with no value for the field (no city yet, no date yet) forms one group
-- whose `group_value` is null. Groups come back largest first, with the name
-- breaking a tie. `shoot_month` groups come back oldest month first, because a
-- month list reads as a timeline.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Flyway runs
-- repeatable scripts in alphabetical order and Postgres checks a SQL function's
-- body when it is created, so this file's name must sort after
-- `R__planner.find_plans.sql`.

DROP FUNCTION IF EXISTS planner.list_plan_counts_by_group(
    uuid, date, date, boolean, boolean, boolean, text[], text[], boolean,
    text, text, text, text, date, date, text
);

CREATE FUNCTION planner.list_plan_counts_by_group(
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
    _group_by text
)
RETURNS TABLE (
    group_value text,
    plan_count  bigint
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        grouped_plan.group_value,
        COUNT(*)
    FROM (
        SELECT
            CASE _group_by
                WHEN 'plan_status' THEN found_plan.plan_status
                WHEN 'shoot_schedule_status' THEN found_plan.shoot_schedule_status
                WHEN 'locality' THEN found_plan.locality
                WHEN 'country' THEN found_plan.country
                WHEN 'shoot_month' THEN to_char(found_plan.shoot_date, 'YYYY-MM')
            END AS group_value
        FROM planner.find_plans(
            _person_id => _person_id,
            _shoot_date_from => _shoot_date_from,
            _shoot_date_to => _shoot_date_to,
            _has_shoot_date => _has_shoot_date,
            _is_past => _is_past,
            _include_archived => _include_archived,
            _plan_statuses => _plan_statuses,
            _shoot_schedule_statuses => _shoot_schedule_statuses,
            _has_approved_location => _has_approved_location,
            _locality => _locality,
            _country => _country,
            _subject_contains => _subject_contains,
            _plan_name_contains => _plan_name_contains,
            _created_from => _created_from,
            _created_to => _created_to,
            _sort_order => NULL,
            _result_limit => NULL
        ) AS found_plan
    ) AS grouped_plan
    GROUP BY grouped_plan.group_value
    ORDER BY
        CASE WHEN _group_by = 'shoot_month' THEN 0 ELSE -COUNT(*) END,
        grouped_plan.group_value ASC NULLS LAST;
$$;
