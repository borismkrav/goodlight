-- `planner.upsert_plan_custom_image`: store a plan's custom hero picture and show it.
--
-- `PlanCustomImageService.store_custom_image` calls this through
-- `DbService.call_sp_one_or_none` with the picture already shrunk to a JPEG. A
-- plan has at most one picture, so a second upload replaces the bytes and moves
-- `updated_at` to now. The new time changes the picture's URL, which makes the
-- browser load the new picture instead of a cached copy.
--
-- One statement also sets `planner.plan.photo_display_mode` to `custom`, so a
-- person who uploads a picture sees it at once and the plan never stores a
-- picture it is not showing right after the upload. The picture insert and the
-- plan update both start from the same lookup of the plan, so an unknown
-- `_plan_id` stores nothing and the function returns zero rows, which the
-- Python side reports as `PlanNotFound`. Without that lookup, the foreign key
-- would raise a database error instead.
--
-- This function is `plpgsql`, not `sql`. A `sql` function is checked when it is
-- created, and `ON CONFLICT ON CONSTRAINT pk_plan_custom_image` needs a
-- constraint that a repeatable script creates after the functions. `plpgsql`
-- checks the statement when the function runs.
--
-- Only the plan id comes back, as a signal that the picture was stored. The row
-- is not returned, because it holds the bytes the caller has just sent, and
-- sending them back would copy the whole picture for nothing.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The DROP
-- line comes first because `CREATE OR REPLACE` cannot change the argument list
-- or the return type.

DROP FUNCTION IF EXISTS planner.upsert_plan_custom_image(uuid, bytea);

CREATE FUNCTION planner.upsert_plan_custom_image(
    _plan_id      uuid,
    _image_bytes  bytea
)
RETURNS TABLE (plan_id uuid)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    WITH plan_to_change AS (
        SELECT planner.plan.plan_id
        FROM planner.plan
        WHERE planner.plan.plan_id = _plan_id
    ),
    stored_image AS (
        INSERT INTO planner.plan_custom_image (plan_id, image_bytes)
        SELECT plan_to_change.plan_id, _image_bytes
        FROM plan_to_change
        ON CONFLICT ON CONSTRAINT pk_plan_custom_image DO UPDATE
            SET image_bytes = EXCLUDED.image_bytes,
                updated_at = now()
        RETURNING planner.plan_custom_image.plan_id
    ),
    shown_plan AS (
        UPDATE planner.plan
        SET photo_display_mode = 'custom'
        FROM plan_to_change
        WHERE planner.plan.plan_id = plan_to_change.plan_id
    )
    SELECT stored_image.plan_id
    FROM stored_image;
END;
$$;
