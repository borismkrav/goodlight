-- Constraints for `gear.mount_adapter`.
--
-- The versioned script creates the columns only. The primary key, the
-- unique adapter, and the checks live here. The foreign keys to `gear.item`
-- and `gear.mount` are in `R__gear.item.sql` and `R__gear.mount.sql`, next
-- to the primary keys they depend on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

ALTER TABLE gear.mount_adapter DROP CONSTRAINT IF EXISTS ck_mount_adapter_record_source;
ALTER TABLE gear.mount_adapter DROP CONSTRAINT IF EXISTS ck_mount_adapter_record_status;
ALTER TABLE gear.mount_adapter DROP CONSTRAINT IF EXISTS ck_mount_adapter_focal_multiplier_positive;
ALTER TABLE gear.mount_adapter DROP CONSTRAINT IF EXISTS ck_mount_adapter_mounts_differ;
ALTER TABLE gear.mount_adapter DROP CONSTRAINT IF EXISTS pk_mount_adapter;
DROP INDEX IF EXISTS gear.ux_mount_adapter_mounts_name;

ALTER TABLE gear.mount_adapter
    ADD CONSTRAINT pk_mount_adapter PRIMARY KEY (item_id);

-- One row per pair of mounts and product name. A missing maker or model
-- becomes an empty string in the index, so two unnamed adapters for the
-- same pair of mounts are the same adapter.
CREATE UNIQUE INDEX ux_mount_adapter_mounts_name
    ON gear.mount_adapter (
        from_mount_id,
        to_mount_id,
        lower(coalesce(maker, '')),
        lower(coalesce(model, ''))
    );

-- An adapter joins two different mounts. The same mount on both sides
-- would not adapt anything.
ALTER TABLE gear.mount_adapter
    ADD CONSTRAINT ck_mount_adapter_mounts_differ
        CHECK (from_mount_id <> to_mount_id);

ALTER TABLE gear.mount_adapter
    ADD CONSTRAINT ck_mount_adapter_focal_multiplier_positive
        CHECK (focal_multiplier > 0);

ALTER TABLE gear.mount_adapter
    ADD CONSTRAINT ck_mount_adapter_record_status
        CHECK (record_status IN ('pending', 'accepted'));

ALTER TABLE gear.mount_adapter
    ADD CONSTRAINT ck_mount_adapter_record_source
        CHECK (record_source IN ('lensfun', 'user_submitted'));

COMMENT ON TABLE gear.mount_adapter IS
    'One lens mount adapter: the mount on the lens side and the mount on the body side.';
