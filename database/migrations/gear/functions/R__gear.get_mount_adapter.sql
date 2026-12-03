-- `gear.get_mount_adapter`: return one adapter with the names of its mounts.
--
-- `gear.insert_mount_adapter` calls this to return the row it stored or
-- found. Both mount names are joined in, so the caller can compare
-- the adapter with a lens or a body by mount name without a second query.
-- It returns zero rows for an unknown id.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP lines come first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS gear.get_mount_adapter(uuid);

CREATE FUNCTION gear.get_mount_adapter(
    _item_id uuid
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
LANGUAGE sql
STABLE
AS $$
    SELECT
        gear.mount_adapter.item_id,
        gear.mount_adapter.maker,
        gear.mount_adapter.model,
        gear.mount_adapter.from_mount_id,
        from_mount.mount_name,
        gear.mount_adapter.to_mount_id,
        to_mount.mount_name,
        gear.mount_adapter.focal_multiplier,
        gear.mount_adapter.keeps_autofocus,
        gear.mount_adapter.record_status::text,
        gear.mount_adapter.record_source::text
    FROM gear.mount_adapter
    JOIN gear.mount AS from_mount ON from_mount.mount_id = gear.mount_adapter.from_mount_id
    JOIN gear.mount AS to_mount ON to_mount.mount_id = gear.mount_adapter.to_mount_id
    WHERE gear.mount_adapter.item_id = _item_id;
$$;
