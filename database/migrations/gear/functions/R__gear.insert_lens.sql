-- `gear.insert_lens`: return the lens with this maker, model, and mount,
-- adding it when new.
--
-- `UserService._insert_lens` calls this when a person describes a lens the
-- catalog does not have, and the seed script calls it once per Lensfun lens
-- and mount. The mount is passed by name. `gear.insert_mount` finds or adds
-- it. The same lens sold for two mounts is two rows, so the mount is part of
-- the lookup. When a row with the same maker, model, and mount already
-- exists, that row is returned and nothing is added, so running the seed
-- again does not create duplicates. A new lens needs two inserts, one into
-- `gear.item` and one into `gear.lens`, and the id the database generates
-- for the item is reused as the lens's id.
--
-- `#variable_conflict use_column` tells `plpgsql` that a bare name means the
-- table column when it matches an output column of the function.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP lines come first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS gear.insert_lens(text, text, text[], text, numeric, numeric, numeric, numeric, text);

CREATE FUNCTION gear.insert_lens(
    _maker                text,
    _model                text,
    _model_aliases        text[],
    _mount_name           text,
    _crop_factor          numeric,
    _focal_length_min_mm  numeric,
    _focal_length_max_mm  numeric,
    _max_aperture         numeric,
    _record_source        text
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
LANGUAGE plpgsql
AS $$
#variable_conflict use_column
DECLARE
    stored_mount_id  uuid;
    stored_item_id   uuid;
BEGIN
    SELECT gear_mount.mount_id
    INTO stored_mount_id
    FROM gear.insert_mount(_mount_name, _record_source) AS gear_mount;

    SELECT gear.lens.item_id
    INTO stored_item_id
    FROM gear.lens
    WHERE lower(gear.lens.maker) = lower(trim(_maker))
      AND lower(gear.lens.model) = lower(trim(_model))
      AND gear.lens.mount_id = stored_mount_id;

    IF stored_item_id IS NULL THEN
        INSERT INTO gear.item (gear_type)
        VALUES ('lens')
        RETURNING gear.item.item_id INTO stored_item_id;

        INSERT INTO gear.lens (
            item_id, maker, model, model_aliases, mount_id, crop_factor,
            focal_length_min_mm, focal_length_max_mm, max_aperture,
            record_status, record_source
        )
        VALUES (
            stored_item_id,
            trim(_maker),
            trim(_model),
            COALESCE(_model_aliases, '{}'),
            stored_mount_id,
            _crop_factor,
            _focal_length_min_mm,
            _focal_length_max_mm,
            _max_aperture,
            CASE WHEN _record_source = 'lensfun' THEN 'accepted' ELSE 'pending' END,
            _record_source
        );
    END IF;

    RETURN QUERY SELECT * FROM gear.get_lens(stored_item_id);
END;
$$;
