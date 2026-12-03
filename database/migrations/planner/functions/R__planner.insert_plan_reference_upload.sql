-- `planner.insert_plan_reference_upload`: add a picture to a plan's mood board.
--
-- `PlanReferenceService.add_uploaded_reference` calls this through
-- `DbService.call_sp_one` with the picture already shrunk to a JPEG, and with
-- that JPEG's width and height in pixels. One statement inserts the reference
-- row and the picture row, so a reference always has a picture. The picture
-- insert reads the new reference's id from the first insert's `RETURNING`
-- rows. Postgres checks the foreign key from the picture to the reference when
-- the whole statement ends, so the order of the two inserts does not matter.
-- The row returned has no image bytes.
--
-- `_original_file_name` is the name of the picked file, stored so a later
-- upload of a file with the same name can be recognised.
--
-- `_source_url` is the page the picture was saved from, such as a Pinterest
-- pin, or an empty string for a file the person uploaded.
--
-- `_plan_reference_folder_id` is the folder the picture is dropped into, or
-- null for the unsorted pictures. The service has already checked that the
-- folder belongs to the plan. A new reference goes last in its group: its
-- `sort_position` is one more than the highest position among the plan's
-- pictures with the same folder (or among the unsorted ones when the folder is
-- null), or 1 for the first. `sort_position` is a place inside one group, so
-- pictures in other groups do not count.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.insert_plan_reference_upload(uuid, bytea, integer, integer, text);
DROP FUNCTION IF EXISTS planner.insert_plan_reference_upload(uuid, uuid, bytea, integer, integer, text);
DROP FUNCTION IF EXISTS planner.insert_plan_reference_upload(uuid, uuid, bytea, integer, integer, text, text);
DROP FUNCTION IF EXISTS planner.insert_plan_reference_upload(uuid, uuid, bytea, integer, integer, text, text, text);

CREATE FUNCTION planner.insert_plan_reference_upload(
    _plan_id                    uuid,
    _plan_reference_folder_id   uuid,
    _image_bytes                bytea,
    _image_width_px             integer,
    _image_height_px            integer,
    _caption                    text,
    _original_file_name         text,
    _source_url                 text
)
RETURNS SETOF planner.plan_reference
LANGUAGE sql
AS $$
    WITH new_reference AS (
        INSERT INTO planner.plan_reference (
            plan_id,
            plan_reference_folder_id,
            caption,
            original_file_name,
            source_url,
            image_width_px,
            image_height_px,
            sort_position
        )
        SELECT
            _plan_id,
            _plan_reference_folder_id,
            _caption,
            _original_file_name,
            _source_url,
            _image_width_px,
            _image_height_px,
            COALESCE(MAX(planner.plan_reference.sort_position), 0) + 1
        FROM planner.plan_reference
        WHERE planner.plan_reference.plan_id = _plan_id
          AND planner.plan_reference.plan_reference_folder_id IS NOT DISTINCT FROM _plan_reference_folder_id
        RETURNING *
    ),
    stored_image AS (
        INSERT INTO planner.plan_reference_image (plan_reference_id, image_bytes)
        SELECT new_reference.plan_reference_id, _image_bytes
        FROM new_reference
    )
    SELECT * FROM new_reference;
$$;
