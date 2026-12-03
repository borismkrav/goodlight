-- Constraints for `gear.mount`.
--
-- The versioned script creates the columns only. The primary key, the
-- unique name, and the checks live here, together with the foreign keys
-- that point at this table from `gear.camera`, `gear.lens`,
-- `gear.mount_adapter`, and `gear.mount_alias`. Dropping `pk_mount` removes
-- those keys, so they are dropped and added again in this file.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Drops
-- go in reverse dependency order and adds in forward order.

ALTER TABLE gear.mount_alias DROP CONSTRAINT IF EXISTS fk_mount_alias_mount;
ALTER TABLE gear.mount_adapter DROP CONSTRAINT IF EXISTS fk_mount_adapter_to_mount;
ALTER TABLE gear.mount_adapter DROP CONSTRAINT IF EXISTS fk_mount_adapter_from_mount;
ALTER TABLE gear.lens DROP CONSTRAINT IF EXISTS fk_lens_mount;
ALTER TABLE gear.camera DROP CONSTRAINT IF EXISTS fk_camera_mount;
ALTER TABLE gear.mount DROP CONSTRAINT IF EXISTS ck_mount_record_source;
ALTER TABLE gear.mount DROP CONSTRAINT IF EXISTS ck_mount_record_status;
ALTER TABLE gear.mount DROP CONSTRAINT IF EXISTS pk_mount;
DROP INDEX IF EXISTS gear.ux_mount_name;

ALTER TABLE gear.mount
    ADD CONSTRAINT pk_mount PRIMARY KEY (mount_id);

-- One row per mount name, ignoring case, so "Sony E" and "sony e" are the
-- same mount.
CREATE UNIQUE INDEX ux_mount_name ON gear.mount (lower(mount_name));

ALTER TABLE gear.mount
    ADD CONSTRAINT ck_mount_record_status
        CHECK (record_status IN ('pending', 'accepted'));

ALTER TABLE gear.mount
    ADD CONSTRAINT ck_mount_record_source
        CHECK (record_source IN ('lensfun', 'user_submitted'));

ALTER TABLE gear.camera
    ADD CONSTRAINT fk_camera_mount
        FOREIGN KEY (mount_id) REFERENCES gear.mount (mount_id);

ALTER TABLE gear.lens
    ADD CONSTRAINT fk_lens_mount
        FOREIGN KEY (mount_id) REFERENCES gear.mount (mount_id);

ALTER TABLE gear.mount_adapter
    ADD CONSTRAINT fk_mount_adapter_from_mount
        FOREIGN KEY (from_mount_id) REFERENCES gear.mount (mount_id);

ALTER TABLE gear.mount_adapter
    ADD CONSTRAINT fk_mount_adapter_to_mount
        FOREIGN KEY (to_mount_id) REFERENCES gear.mount (mount_id);

ALTER TABLE gear.mount_alias
    ADD CONSTRAINT fk_mount_alias_mount
        FOREIGN KEY (mount_id) REFERENCES gear.mount (mount_id);

COMMENT ON TABLE gear.mount IS
    'One lens mount. A lens fits a camera body when both name the same mount.';
