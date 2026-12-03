-- `planner.delete_plan_reference_folder`: remove one folder from a plan's mood board, and return it.
--
-- `PlanReferenceService.delete_folder` calls this through
-- `DbService.call_sp_one_or_none`. `_plan_id` is part of the match, so a folder
-- id that belongs to another plan deletes nothing and returns no row.
--
-- The pictures in the folder are deleted with it, because
-- `fk_plan_reference_folder` is `ON DELETE CASCADE`, and so are the picture
-- rows of uploaded references (`fk_plan_reference_image_reference` also
-- cascades). The row returned is the folder as it was.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.delete_plan_reference_folder(uuid, uuid);

CREATE FUNCTION planner.delete_plan_reference_folder(
    _plan_id                   uuid,
    _plan_reference_folder_id  uuid
)
RETURNS SETOF planner.plan_reference_folder
LANGUAGE sql
AS $$
    DELETE FROM planner.plan_reference_folder
    WHERE planner.plan_reference_folder.plan_id = _plan_id
      AND planner.plan_reference_folder.plan_reference_folder_id = _plan_reference_folder_id
    RETURNING *;
$$;
