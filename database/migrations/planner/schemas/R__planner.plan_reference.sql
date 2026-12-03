-- Constraints for `planner.plan_reference`.
--
-- The versioned script creates the columns only. The primary key, the checks,
-- the index, and the foreign key from `planner.plan_reference_image` live here.
-- The foreign key from this table to `planner.plan` is in
-- `R__planner.plan.sql`, and the one to `planner.plan_reference_folder` is in
-- `R__planner.plan_reference_folder.sql`, next to the primary keys they depend on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Each
-- constraint is dropped and added again, so the definitions below are the
-- ones in the database after every run.
--
-- `fk_plan_reference_image_reference` points at `pk_plan_reference`, and
-- dropping a primary key removes every foreign key that references it, so the
-- foreign key lives in this file and is dropped before the key and added
-- after it.

DROP INDEX IF EXISTS planner.ix_plan_reference_plan_id;
ALTER TABLE planner.plan_reference_image DROP CONSTRAINT IF EXISTS fk_plan_reference_image_reference;
ALTER TABLE planner.plan_reference DROP CONSTRAINT IF EXISTS ck_plan_reference_source_url_length;
ALTER TABLE planner.plan_reference DROP CONSTRAINT IF EXISTS ck_plan_reference_original_file_name_length;
ALTER TABLE planner.plan_reference DROP CONSTRAINT IF EXISTS ck_plan_reference_tags_count;
ALTER TABLE planner.plan_reference DROP CONSTRAINT IF EXISTS ck_plan_reference_image_size_positive;
ALTER TABLE planner.plan_reference DROP CONSTRAINT IF EXISTS ck_plan_reference_sort_position_positive;
ALTER TABLE planner.plan_reference DROP CONSTRAINT IF EXISTS ck_plan_reference_caption_length;
ALTER TABLE planner.plan_reference DROP CONSTRAINT IF EXISTS pk_plan_reference;

ALTER TABLE planner.plan_reference
    ADD CONSTRAINT pk_plan_reference PRIMARY KEY (plan_reference_id);

ALTER TABLE planner.plan_reference
    ADD CONSTRAINT ck_plan_reference_caption_length
        CHECK (char_length(caption) <= 300);

ALTER TABLE planner.plan_reference
    ADD CONSTRAINT ck_plan_reference_sort_position_positive
        CHECK (sort_position >= 1);

-- A picture with no width or height could not be laid out, so the size is
-- required to be positive.
ALTER TABLE planner.plan_reference
    ADD CONSTRAINT ck_plan_reference_image_size_positive
        CHECK (image_width_px >= 1 AND image_height_px >= 1);

-- The same limit as `MAXIMUM_TAGS_PER_REFERENCE` in `plan_reference_models.py`,
-- so a reference never carries a long row of tags that would not fit its tile.
ALTER TABLE planner.plan_reference
    ADD CONSTRAINT ck_plan_reference_tags_count
        CHECK (cardinality(tags) <= 8);

-- The longest file name the file systems the person uses allow, so a stored
-- name is never longer than the one on their disk.
ALTER TABLE planner.plan_reference
    ADD CONSTRAINT ck_plan_reference_original_file_name_length
        CHECK (char_length(original_file_name) <= 255);

-- A page address is far below this in practice. The limit stops a request from
-- storing an unbounded string in a column that every list of references reads.
ALTER TABLE planner.plan_reference
    ADD CONSTRAINT ck_plan_reference_source_url_length
        CHECK (char_length(source_url) <= 2048);

CREATE INDEX ix_plan_reference_plan_id ON planner.plan_reference (plan_id);

-- The picture goes with its reference, so deleting a reference never leaves
-- image bytes behind.
ALTER TABLE planner.plan_reference_image
    ADD CONSTRAINT fk_plan_reference_image_reference
        FOREIGN KEY (plan_reference_id) REFERENCES planner.plan_reference (plan_reference_id)
        ON DELETE CASCADE;

COMMENT ON TABLE planner.plan_reference IS
    'One mood board reference of a plan: a stored copy of a picture (uploaded, or saved from Pinterest), with its size, a caption, tags, an optional folder, and the page it came from when there is one.';
