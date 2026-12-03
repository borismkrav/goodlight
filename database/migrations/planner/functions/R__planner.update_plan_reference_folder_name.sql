-- `planner.update_plan_reference_folder_name`: rename one folder of a plan's mood board.
--
-- `PlanReferenceService.rename_folder` calls this through
-- `DbService.call_sp_one_or_none`. `_plan_id` is part of the match, so a folder
-- id that belongs to another plan changes nothing and returns no row, which the
-- service reports as "not on this plan". `updated_at` moves to now.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.update_plan_reference_folder_name(uuid, uuid, text);

CREATE FUNCTION planner.update_plan_reference_folder_name(
    _plan_id                   uuid,
    _plan_reference_folder_id  uuid,
    _folder_name               text
)
RETURNS SETOF planner.plan_reference_folder
LANGUAGE sql
AS $$
    UPDATE planner.plan_reference_folder
    SET folder_name = _folder_name,
        updated_at = now()
    WHERE planner.plan_reference_folder.plan_id = _plan_id
      AND planner.plan_reference_folder.plan_reference_folder_id = _plan_reference_folder_id
    RETURNING *;
$$;
