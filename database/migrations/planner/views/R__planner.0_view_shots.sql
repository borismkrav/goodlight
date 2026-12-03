-- Create the view `planner.shots`: every shot with the kit items planned for it.
--
-- `planner.shot` has no column for kit items, because a shot may need several
-- and they are rows of `planner.shot_plan_gear`. This view returns each shot
-- row unchanged plus `plan_gear_ids`, the ids of its kit items in the order
-- the person picked them, or an empty array for a shot with none. The shot
-- stored functions return this view's rows, so `ShotService` reads one shot
-- with its items in one call and no caller has to look the items up.
--
-- This is a repeatable script, so it is edited in place. Its name starts with
-- `0_` so Flyway runs it before the stored functions that return its row
-- type: repeatable scripts run in alphabetical order, and `0` sorts before
-- every letter.

CREATE OR REPLACE VIEW planner.shots AS
SELECT
    planner.shot.*,
    ARRAY(
        SELECT planner.shot_plan_gear.plan_gear_id
        FROM planner.shot_plan_gear
        WHERE planner.shot_plan_gear.shot_id = planner.shot.shot_id
        ORDER BY planner.shot_plan_gear.sequence
    ) AS plan_gear_ids
FROM planner.shot;
