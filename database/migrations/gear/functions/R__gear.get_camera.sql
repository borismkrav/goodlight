-- `gear.get_camera`: return one camera with the name of its mount.
--
-- `gear.insert_camera` calls this to return the row it stored or found.
-- The mount name is joined in, so the caller does not need a second query
-- to learn which mount the body uses. It returns zero rows for an unknown id.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP lines come first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS gear.get_camera(uuid);

CREATE FUNCTION gear.get_camera(
    _item_id uuid
)
RETURNS TABLE (
    item_id        uuid,
    maker          text,
    model          text,
    model_aliases  text[],
    mount_id       uuid,
    mount_name     text,
    crop_factor    numeric,
    record_status  text,
    record_source  text
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        gear.camera.item_id,
        gear.camera.maker,
        gear.camera.model,
        gear.camera.model_aliases,
        gear.camera.mount_id,
        gear.mount.mount_name,
        gear.camera.crop_factor,
        gear.camera.record_status::text,
        gear.camera.record_source::text
    FROM gear.camera
    JOIN gear.mount ON gear.mount.mount_id = gear.camera.mount_id
    WHERE gear.camera.item_id = _item_id;
$$;
