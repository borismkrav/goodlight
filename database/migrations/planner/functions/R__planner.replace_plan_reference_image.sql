-- `planner.replace_plan_reference_image`: swap the picture of one reference, or return no row.
--
-- `PlanReferenceService.replace_reference_image` calls this through
-- `DbService.call_sp_one_or_none` with the new picture already shrunk to a
-- JPEG, and with that JPEG's width and height in pixels. The reference keeps
-- its id, caption, tags, folder, and place on the board; only what describes
-- the picture changes: its size, the name of the file it came from, and
-- `image_stored_at`, which moves forward so the picture's URL changes and the
-- browser does not show the cached old picture.
--
-- One statement updates the reference row and the picture row. The reference
-- update checks that the reference belongs to `_plan_id`, so an id from another
-- plan changes nothing and returns no row; the picture update reads the
-- reference's id from that update's `RETURNING` rows, so it runs only for a
-- reference that was found. The row returned has no image bytes.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.replace_plan_reference_image(uuid, uuid, bytea, integer, integer, text);

CREATE FUNCTION planner.replace_plan_reference_image(
    _plan_id                uuid,
    _plan_reference_id      uuid,
    _image_bytes            bytea,
    _image_width_px         integer,
    _image_height_px        integer,
    _original_file_name     text
)
RETURNS SETOF planner.plan_reference
LANGUAGE sql
AS $$
    WITH replaced_reference AS (
        UPDATE planner.plan_reference
        SET image_width_px = _image_width_px,
            image_height_px = _image_height_px,
            original_file_name = _original_file_name,
            image_stored_at = now()
        WHERE planner.plan_reference.plan_id = _plan_id
          AND planner.plan_reference.plan_reference_id = _plan_reference_id
        RETURNING *
    ),
    replaced_image AS (
        UPDATE planner.plan_reference_image
        SET image_bytes = _image_bytes,
            updated_at = now()
        FROM replaced_reference
        WHERE planner.plan_reference_image.plan_reference_id = replaced_reference.plan_reference_id
    )
    SELECT * FROM replaced_reference;
$$;
