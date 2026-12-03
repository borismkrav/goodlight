-- `planner.list_person_mount_adapters`: return the adapters a person owns.
--
-- `UserService._list_person_mount_adapters` calls this. Each row is the
-- catalog adapter, with the names of both mounts, plus how many the person
-- owns, whether it is the person's default adapter, and whether it is
-- archived. A lens on one mount works on a body of another mount only when
-- an owned adapter joins the two mounts, so `find_camera_lens_fits` needs
-- these rows.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS planner.list_person_mount_adapters(uuid);

CREATE FUNCTION planner.list_person_mount_adapters(
    _person_id uuid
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
    record_source     text,
    quantity          integer,
    is_default        boolean,
    is_archived       boolean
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
        gear.mount_adapter.record_source::text,
        planner.person_gear.quantity,
        planner.person_gear.is_default,
        planner.person_gear.is_archived
    FROM planner.person_gear
    JOIN gear.mount_adapter ON gear.mount_adapter.item_id = planner.person_gear.item_id
    JOIN gear.mount AS from_mount ON from_mount.mount_id = gear.mount_adapter.from_mount_id
    JOIN gear.mount AS to_mount ON to_mount.mount_id = gear.mount_adapter.to_mount_id
    WHERE planner.person_gear.person_id = _person_id
    ORDER BY gear.mount_adapter.maker, gear.mount_adapter.model;
$$;
