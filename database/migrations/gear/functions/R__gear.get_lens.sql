-- `gear.get_lens`: return one lens with the name of its mount.
--
-- `gear.insert_lens` calls this to return the row it stored or found. The
-- mount name is joined in, so the caller does not need a second query to
-- learn which mount the lens uses. It returns zero rows for an unknown id.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP lines come first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS gear.get_lens(uuid);

CREATE FUNCTION gear.get_lens(
    _item_id uuid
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
    record_source        text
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
        gear.lens.record_source::text
    FROM gear.lens
    JOIN gear.mount ON gear.mount.mount_id = gear.lens.mount_id
    WHERE gear.lens.item_id = _item_id;
$$;
