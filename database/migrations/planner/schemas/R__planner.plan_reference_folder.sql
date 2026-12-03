-- Constraints for `planner.plan_reference_folder`.
--
-- The versioned script creates the columns only. The primary key, the checks,
-- the index, and the foreign key from `planner.plan_reference` live here. The
-- foreign key to `planner.plan` is in `R__planner.plan.sql`, next to the
-- primary key it depends on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Each
-- constraint is dropped and added again, so the definitions below are the
-- ones in the database after every run.
--
-- `fk_plan_reference_folder` points at `pk_plan_reference_folder`, and dropping
-- a primary key removes every foreign key that references it, so the foreign
-- key lives in this file and is dropped before the key and added after it.

ALTER TABLE planner.plan_reference DROP CONSTRAINT IF EXISTS fk_plan_reference_folder;
DROP INDEX IF EXISTS planner.ix_plan_reference_folder_plan_id_sort_position;
ALTER TABLE planner.plan_reference_folder DROP CONSTRAINT IF EXISTS ck_plan_reference_folder_name_length;
ALTER TABLE planner.plan_reference_folder DROP CONSTRAINT IF EXISTS ck_plan_reference_folder_name_not_blank;
ALTER TABLE planner.plan_reference_folder DROP CONSTRAINT IF EXISTS ck_plan_reference_folder_sort_position_positive;
ALTER TABLE planner.plan_reference_folder DROP CONSTRAINT IF EXISTS pk_plan_reference_folder;

ALTER TABLE planner.plan_reference_folder
    ADD CONSTRAINT pk_plan_reference_folder PRIMARY KEY (plan_reference_folder_id);

ALTER TABLE planner.plan_reference_folder
    ADD CONSTRAINT ck_plan_reference_folder_sort_position_positive
        CHECK (sort_position >= 1);

ALTER TABLE planner.plan_reference_folder
    ADD CONSTRAINT ck_plan_reference_folder_name_not_blank
        CHECK (btrim(folder_name) <> '');

ALTER TABLE planner.plan_reference_folder
    ADD CONSTRAINT ck_plan_reference_folder_name_length
        CHECK (char_length(folder_name) <= 60);

CREATE INDEX ix_plan_reference_folder_plan_id_sort_position
    ON planner.plan_reference_folder (plan_id, sort_position);

-- Deleting a folder deletes its pictures too, and the picture rows of uploaded
-- references go with them (`fk_plan_reference_image_reference` cascades).
ALTER TABLE planner.plan_reference
    ADD CONSTRAINT fk_plan_reference_folder
        FOREIGN KEY (plan_reference_folder_id)
        REFERENCES planner.plan_reference_folder (plan_reference_folder_id)
        ON DELETE CASCADE;

COMMENT ON TABLE planner.plan_reference_folder IS
    'A folder of a plan''s mood board: a name and its order on the board. A folder groups pictures on the Moodboard tab only. Deleting one deletes its pictures too.';
