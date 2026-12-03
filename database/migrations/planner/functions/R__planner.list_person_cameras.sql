-- `planner.list_person_cameras`: return the camera bodies a person owns.
--
-- `UserService._list_person_cameras` calls this. Each row is the catalog
-- camera, with the name of its mount, plus how many the person owns, whether
-- it is the person's default camera, and whether it is archived. Archived
-- bodies are returned too, because the Gear screen shows them greyed out and
-- the app offers to unarchive one when the person adds it again. Callers
-- that need only the gear in use filter on `is_archived`.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS planner.list_person_cameras(uuid);

CREATE FUNCTION planner.list_person_cameras(
    _person_id uuid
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
    record_source  text,
    quantity       integer,
    is_default     boolean,
    is_archived    boolean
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
        gear.camera.record_source::text,
        planner.person_gear.quantity,
        planner.person_gear.is_default,
        planner.person_gear.is_archived
    FROM planner.person_gear
    JOIN gear.camera ON gear.camera.item_id = planner.person_gear.item_id
    JOIN gear.mount ON gear.mount.mount_id = gear.camera.mount_id
    WHERE planner.person_gear.person_id = _person_id
    ORDER BY gear.camera.maker, gear.camera.model;
$$;
