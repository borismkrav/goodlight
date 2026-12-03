-- `gear.insert_camera`: return the camera with this maker, model, and
-- mount, adding it when new.
--
-- `UserService._insert_camera` calls this when a person describes a body
-- the catalog does not have, and the seed script calls it once per Lensfun
-- camera. The mount is passed by name. `gear.insert_mount` finds or adds it,
-- so the caller never handles a mount id. When a row with the same maker,
-- model, and mount already exists, that row is returned and nothing is
-- added, so running the seed again does not create duplicates. A new camera
-- needs two inserts, one into `gear.item` and one into `gear.camera`, and
-- the id database generates for the item is reused as the camera's id.
--
-- `#variable_conflict use_column` tells `plpgsql` that a bare name means the
-- table column when it matches an output column of the function.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP lines come first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS gear.insert_camera(text, text, text[], text, numeric, text);

CREATE FUNCTION gear.insert_camera(
    _maker          text,
    _model          text,
    _model_aliases  text[],
    _mount_name     text,
    _crop_factor    numeric,
    _record_source  text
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

    SELECT gear.camera.item_id
    INTO stored_item_id
    FROM gear.camera
    WHERE lower(gear.camera.maker) = lower(trim(_maker))
      AND lower(gear.camera.model) = lower(trim(_model))
      AND gear.camera.mount_id = stored_mount_id;

    IF stored_item_id IS NULL THEN
        INSERT INTO gear.item (gear_type)
        VALUES ('camera')
        RETURNING gear.item.item_id INTO stored_item_id;

        INSERT INTO gear.camera (
            item_id, maker, model, model_aliases, mount_id,
            crop_factor, record_status, record_source
        )
        VALUES (
            stored_item_id,
            trim(_maker),
            trim(_model),
            COALESCE(_model_aliases, '{}'),
            stored_mount_id,
            _crop_factor,
            CASE WHEN _record_source = 'lensfun' THEN 'accepted' ELSE 'pending' END,
            _record_source
        );
    END IF;

    RETURN QUERY SELECT * FROM gear.get_camera(stored_item_id);
END;
$$;
