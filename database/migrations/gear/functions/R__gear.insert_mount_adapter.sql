-- `gear.insert_mount_adapter`: return the adapter with these mounts and
-- name, adding it when new.
--
-- `UserService._insert_mount_adapter` calls this when a person describes
-- an adapter the catalog does not have. Both mounts are passed by name.
-- `gear.insert_mount` finds or adds each of them. When an adapter with the
-- same pair of mounts and the same maker and model already exists, that row
-- is returned and nothing is added. A missing maker or model is compared as
-- an empty string, so two unnamed adapters for the same pair of mounts are
-- the same adapter. A new adapter needs two inserts, one into `gear.item`
-- and one into `gear.mount_adapter`, and the id the database generates for
-- the item is reused as the adapter's id.
--
-- `#variable_conflict use_column` tells `plpgsql` that a bare name means the
-- table column when it matches an output column of the function.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP lines come first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS gear.insert_mount_adapter(text, text, text, text, numeric, boolean, text);

CREATE FUNCTION gear.insert_mount_adapter(
    _maker             text,
    _model             text,
    _from_mount_name   text,
    _to_mount_name     text,
    _focal_multiplier  numeric,
    _keeps_autofocus   boolean,
    _record_source     text
)
RETURNS TABLE (
    item_id           uuid,
    maker             text,
    model             text,
    from_mount_id     uuid,
    from_mount_name   text,
    to_mount_id       uuid,
    to_mount_name     text,
    focal_multiplier  numeric,
    keeps_autofocus   boolean,
    record_status     text,
    record_source     text
)
LANGUAGE plpgsql
AS $$
#variable_conflict use_column
DECLARE
    stored_from_mount_id  uuid;
    stored_to_mount_id    uuid;
    stored_item_id        uuid;
BEGIN
    SELECT gear_mount.mount_id
    INTO stored_from_mount_id
    FROM gear.insert_mount(_from_mount_name, _record_source) AS gear_mount;

    SELECT gear_mount.mount_id
    INTO stored_to_mount_id
    FROM gear.insert_mount(_to_mount_name, _record_source) AS gear_mount;

    SELECT gear.mount_adapter.item_id
    INTO stored_item_id
    FROM gear.mount_adapter
    WHERE gear.mount_adapter.from_mount_id = stored_from_mount_id
      AND gear.mount_adapter.to_mount_id = stored_to_mount_id
      AND lower(coalesce(gear.mount_adapter.maker, '')) = lower(coalesce(trim(_maker), ''))
      AND lower(coalesce(gear.mount_adapter.model, '')) = lower(coalesce(trim(_model), ''));

    IF stored_item_id IS NULL THEN
        INSERT INTO gear.item (gear_type)
        VALUES ('mount_adapter')
        RETURNING gear.item.item_id INTO stored_item_id;

        INSERT INTO gear.mount_adapter (
            item_id, maker, model, from_mount_id, to_mount_id,
            focal_multiplier, keeps_autofocus, record_status, record_source
        )
        VALUES (
            stored_item_id,
            NULLIF(trim(_maker), ''),
            NULLIF(trim(_model), ''),
            stored_from_mount_id,
            stored_to_mount_id,
            COALESCE(_focal_multiplier, 1),
            _keeps_autofocus,
            CASE WHEN _record_source = 'lensfun' THEN 'accepted' ELSE 'pending' END,
            _record_source
        );
    END IF;

    RETURN QUERY SELECT * FROM gear.get_mount_adapter(stored_item_id);
END;
$$;
