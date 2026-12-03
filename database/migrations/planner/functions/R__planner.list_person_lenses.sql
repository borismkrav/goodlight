-- `planner.list_person_lenses`: return the lenses a person owns.
--
-- `UserService._list_person_lenses` calls this. Each row is the catalog
-- lens, with the name of its mount, plus how many the person owns, whether
-- it is the person's default lens, and whether it is archived. Archived
-- lenses are returned too, for the same reason as in
-- `planner.list_person_cameras`. `UserService` reads these rows to work out
-- which lenses fit which body on the Gear screen.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS planner.list_person_lenses(uuid);

CREATE FUNCTION planner.list_person_lenses(
    _person_id uuid
)
RETURNS TABLE (
    item_id              uuid,
    maker                text,
    model                text,
    model_aliases        text[],
    mount_id             uuid,
    mount_name           text,
    crop_factor          numeric,
    focal_length_min_mm  numeric,
    focal_length_max_mm  numeric,
    max_aperture         numeric,
    filter_thread_mm     numeric,
    record_status        text,
    record_source        text,
    quantity             integer,
    is_default           boolean,
    is_archived          boolean
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        gear.lens.item_id,
        gear.lens.maker,
        gear.lens.model,
        gear.lens.model_aliases,
        gear.lens.mount_id,
        gear.mount.mount_name,
        gear.lens.crop_factor,
        gear.lens.focal_length_min_mm,
        gear.lens.focal_length_max_mm,
        gear.lens.max_aperture,
        gear.lens.filter_thread_mm,
        gear.lens.record_status::text,
        gear.lens.record_source::text,
        planner.person_gear.quantity,
        planner.person_gear.is_default,
        planner.person_gear.is_archived
    FROM planner.person_gear
    JOIN gear.lens ON gear.lens.item_id = planner.person_gear.item_id
    JOIN gear.mount ON gear.mount.mount_id = gear.lens.mount_id
    WHERE planner.person_gear.person_id = _person_id
    ORDER BY gear.lens.maker, gear.lens.model, gear.mount.mount_name;
$$;
