-- `gear.find_mount_adapters`: return the adapters that join two mounts.
--
-- `GearReviewService` calls this when a person says they have an
-- adapter from one mount to another. The mounts are passed by name and
-- compared ignoring case. Every adapter for that pair comes back, so the
-- Python side can choose by maker and model, or reuse the only one. It
-- returns zero rows when no adapter for the pair is in the catalog.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP lines come first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS gear.find_mount_adapters(text, text);

CREATE FUNCTION gear.find_mount_adapters(
    _from_mount_name  text,
    _to_mount_name    text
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
    WHERE lower(from_mount.mount_name) = lower(trim(_from_mount_name))
      AND lower(to_mount.mount_name) = lower(trim(_to_mount_name))
    ORDER BY gear.mount_adapter.maker, gear.mount_adapter.model;
$$;
