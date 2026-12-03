-- `planner.list_plan_references`: return every mood board reference of one plan, in board order.
--
-- `PlanReferenceService` calls this through `DbService.call_sp_many`. The rows
-- come from `planner.plan_reference` only, so no image bytes leave the database
-- here: the browser loads each uploaded picture with its own request to the
-- image route.
--
-- The order is the order the Moodboard tab draws: unsorted pictures first, then
-- each folder in its own order, and inside a group by `sort_position`. The left
-- join keeps unsorted pictures, whose folder is null; `NULLS FIRST` puts them
-- before every folder. The time and the id are tie-breakers, so two references
-- with one position never swap between reloads.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.list_plan_references(uuid);

CREATE FUNCTION planner.list_plan_references(
    _plan_id uuid
)
RETURNS SETOF planner.plan_reference
LANGUAGE sql
STABLE
AS $$
    SELECT planner.plan_reference.*
    FROM planner.plan_reference
    LEFT JOIN planner.plan_reference_folder
        ON planner.plan_reference_folder.plan_reference_folder_id
            = planner.plan_reference.plan_reference_folder_id
    WHERE planner.plan_reference.plan_id = _plan_id
    ORDER BY planner.plan_reference_folder.sort_position NULLS FIRST,
             planner.plan_reference.sort_position,
             planner.plan_reference.created_at,
             planner.plan_reference.plan_reference_id;
$$;
