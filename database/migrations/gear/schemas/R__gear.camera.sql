-- Constraints for `gear.camera`.
--
-- The versioned script creates the columns only. The primary key, the
-- unique camera, and the checks live here. The foreign
-- keys to `gear.item` and `gear.mount` are in `R__gear.item.sql` and
-- `R__gear.mount.sql`, next to the primary keys they depend on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

ALTER TABLE gear.camera DROP CONSTRAINT IF EXISTS ck_camera_record_source;
ALTER TABLE gear.camera DROP CONSTRAINT IF EXISTS ck_camera_record_status;
ALTER TABLE gear.camera DROP CONSTRAINT IF EXISTS ck_camera_crop_factor_positive;
ALTER TABLE gear.camera DROP CONSTRAINT IF EXISTS pk_camera;
DROP INDEX IF EXISTS gear.ux_camera_maker_model_mount;

ALTER TABLE gear.camera
    ADD CONSTRAINT pk_camera PRIMARY KEY (item_id);

-- One row per maker, model, and mount, ignoring case.
CREATE UNIQUE INDEX ux_camera_maker_model_mount
    ON gear.camera (lower(maker), lower(model), mount_id);

ALTER TABLE gear.camera
    ADD CONSTRAINT ck_camera_crop_factor_positive
        CHECK (crop_factor > 0);

ALTER TABLE gear.camera
    ADD CONSTRAINT ck_camera_record_status
        CHECK (record_status IN ('pending', 'accepted'));

ALTER TABLE gear.camera
    ADD CONSTRAINT ck_camera_record_source
        CHECK (record_source IN ('lensfun', 'user_submitted'));

COMMENT ON TABLE gear.camera IS 'One row per camera body, with its mount and crop factor.';
