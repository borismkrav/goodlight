-- `planner.insert_plan_reference_folder`: add one folder to the top of a plan's mood board, and return it.
--
-- `PlanReferenceService.add_folder` calls this through `DbService.call_sp_one`
-- when the person creates a folder. The new folder takes place 1, the top of the
-- board, so the person sees it without scrolling. The plan's existing folders
-- each move down one place first, which keeps every `sort_position` unique and
-- at least 1 (the table's check).
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.insert_plan_reference_folder(uuid, text);

CREATE FUNCTION planner.insert_plan_reference_folder(
    _plan_id      uuid,
    _folder_name  text
)
RETURNS SETOF planner.plan_reference_folder
LANGUAGE sql
AS $$
    WITH moved_down AS (
        UPDATE planner.plan_reference_folder
        SET sort_position = planner.plan_reference_folder.sort_position + 1,
            updated_at = now()
        WHERE planner.plan_reference_folder.plan_id = _plan_id
    )
    INSERT INTO planner.plan_reference_folder (plan_id, folder_name, sort_position)
    VALUES (_plan_id, _folder_name, 1)
    RETURNING *;
$$;
