-- Constraints for `gear.lens`.
--
-- The versioned script creates the columns only. The primary key, the
-- unique lens, and the checks live here. The foreign keys
-- to `gear.item` and `gear.mount` are in `R__gear.item.sql` and
-- `R__gear.mount.sql`, next to the primary keys they depend on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

ALTER TABLE gear.lens DROP CONSTRAINT IF EXISTS ck_lens_record_source;
ALTER TABLE gear.lens DROP CONSTRAINT IF EXISTS ck_lens_record_status;
ALTER TABLE gear.lens DROP CONSTRAINT IF EXISTS ck_lens_filter_thread_positive;
ALTER TABLE gear.lens DROP CONSTRAINT IF EXISTS ck_lens_focal_length_order;
ALTER TABLE gear.lens DROP CONSTRAINT IF EXISTS ck_lens_crop_factor_positive;
ALTER TABLE gear.lens DROP CONSTRAINT IF EXISTS pk_lens;
DROP INDEX IF EXISTS gear.ux_lens_maker_model_mount;

ALTER TABLE gear.lens
    ADD CONSTRAINT pk_lens PRIMARY KEY (item_id);

-- One row per maker, model, and mount, ignoring case.
CREATE UNIQUE INDEX ux_lens_maker_model_mount
    ON gear.lens (lower(maker), lower(model), mount_id);

ALTER TABLE gear.lens
    ADD CONSTRAINT ck_lens_crop_factor_positive
        CHECK (crop_factor IS NULL OR crop_factor > 0);

-- The shortest focal length cannot be longer than the longest one.
ALTER TABLE gear.lens
    ADD CONSTRAINT ck_lens_focal_length_order
        CHECK (focal_length_min_mm <= focal_length_max_mm);

-- A null filter thread means the size is not known.
ALTER TABLE gear.lens
    ADD CONSTRAINT ck_lens_filter_thread_positive
        CHECK (filter_thread_mm IS NULL OR filter_thread_mm > 0);

ALTER TABLE gear.lens
    ADD CONSTRAINT ck_lens_record_status
        CHECK (record_status IN ('pending', 'accepted'));

ALTER TABLE gear.lens
    ADD CONSTRAINT ck_lens_record_source
        CHECK (record_source IN ('lensfun', 'user_submitted'));

COMMENT ON TABLE gear.lens IS 'One row per lens in one mount.';
