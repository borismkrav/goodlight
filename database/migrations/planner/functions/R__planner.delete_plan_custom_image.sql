-- `planner.delete_plan_custom_image`: remove a plan's custom hero picture.
--
-- `PlanCustomImageService.remove_custom_image` calls this through
-- `DbService.call_sp_many` when the person removes the picture. One statement
-- deletes the picture row and, when the hero was showing it
-- (`photo_display_mode` is `custom`), sets the mode back to `city`. Without the
-- reset, the plan would keep asking for a picture that no longer exists. A plan
-- showing its city or location photo keeps that choice.
--
-- Only the plan id of the deleted picture comes back, and the caller ignores it.
-- The row itself is not returned, because it holds the picture's bytes, which
-- the caller has no use for. A plan with no custom image returns zero rows, so
-- removing twice is safe.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.delete_plan_custom_image(uuid);

CREATE FUNCTION planner.delete_plan_custom_image(_plan_id uuid)
RETURNS TABLE (plan_id uuid)
LANGUAGE sql
AS $$
    WITH deleted_image AS (
        DELETE FROM planner.plan_custom_image
        WHERE planner.plan_custom_image.plan_id = _plan_id
        RETURNING planner.plan_custom_image.plan_id
    ),
    reset_plan AS (
        UPDATE planner.plan
        SET photo_display_mode = 'city'
        WHERE planner.plan.plan_id = _plan_id
          AND planner.plan.photo_display_mode = 'custom'
    )
    SELECT deleted_image.plan_id
    FROM deleted_image;
$$;
