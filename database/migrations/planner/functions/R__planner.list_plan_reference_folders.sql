-- `planner.list_plan_reference_folders`: return every mood board folder of one plan, in board order.
--
-- `PlanReferenceService.list_folders` calls this through
-- `DbService.call_sp_many`. The order is the order the Moodboard tab draws the
-- folders from top to bottom, with the time and the id as tie-breakers so two
-- folders with one position never swap between reloads.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.list_plan_reference_folders(uuid);

CREATE FUNCTION planner.list_plan_reference_folders(
    _plan_id uuid
)
RETURNS SETOF planner.plan_reference_folder
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.plan_reference_folder
    WHERE planner.plan_reference_folder.plan_id = _plan_id
    ORDER BY planner.plan_reference_folder.sort_position,
             planner.plan_reference_folder.created_at,
             planner.plan_reference_folder.plan_reference_folder_id;
$$;
