-- `planner.list_plans`: return one person's plans, each with its current pairing.
--
-- `PlanService.list_plans` calls this through `DbService.call_sp_many`.
-- The plans screen renders this list. Another person's plans never appear.
-- Plans are in shoot order: the earliest `shoot_date` of the current schedule
-- comes first, so the next shoot is at the top. On the same day, the earlier
-- start comes first: a window that starts after midnight
-- (`window_starts_next_day`) sorts after every window that starts on the
-- date, then by `window_start_local`. Both are columns of `planner.shoot_schedule`
-- (a `DATE` and a `TIME`), so the function joins the current schedule row by
-- `shoot_schedule_id` and sorts by those columns as calendar values. The view
-- row only carries them inside the `shoot_schedule` JSON, which would need a
-- cast from text. A plan with no date yet (the user
-- is still giving the schedule, or named only "tomorrow" before the city is
-- known) goes last, the same place the screen's own shoot date sort puts it.
-- Among rows that still tie, the newest `created_at` is first, and `plan_id`
-- breaks a tie when two rows share a timestamp. An empty table returns zero
-- rows, which the screen shows as the blank frame.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. To
-- change the function, edit this file; do not add a new versioned script.
--
-- The DROP comes first because `CREATE OR REPLACE` cannot change the
-- return type of an existing function.

DROP FUNCTION IF EXISTS planner.list_plans();
DROP FUNCTION IF EXISTS planner.list_plans(uuid);

CREATE FUNCTION planner.list_plans(
    _person_id uuid
)
RETURNS SETOF planner.plans_with_current_pairing
LANGUAGE sql
STABLE
AS $$
    SELECT person_plan.*
    FROM planner.plans_with_current_pairing AS person_plan
    JOIN planner.shoot_schedule AS current_schedule
        ON current_schedule.shoot_schedule_id = person_plan.shoot_schedule_id
    WHERE person_plan.person_id = _person_id
    ORDER BY
        current_schedule.shoot_date ASC NULLS LAST,
        current_schedule.window_starts_next_day ASC,
        current_schedule.window_start_local ASC NULLS LAST,
        person_plan.created_at DESC,
        person_plan.plan_id DESC;
$$;
