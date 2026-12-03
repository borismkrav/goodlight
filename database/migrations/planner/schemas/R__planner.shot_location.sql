-- Constraints for `planner.shot_location`.
--
-- The versioned script creates the columns only. The primary key, the checks,
-- and the index live here. The foreign key to `planner.plan` is in
-- `R__planner.plan.sql`, next to the primary key it depends on.
--
-- `fk_shot_setup_shot_location` points at `pk_shot_location`, and dropping a
-- primary key removes every foreign key that references it. Keeping that
-- foreign key in this file means one run drops and re-creates it with the
-- primary key. If it lived in `R__planner.shot_setup.sql`, an edit here would
-- remove it and Flyway would not re-run that other file.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Each
-- constraint is dropped and added again, so the definitions below are the
-- ones in the database after every run.

ALTER TABLE planner.shot_setup DROP CONSTRAINT IF EXISTS fk_shot_setup_shot_location;
DROP INDEX IF EXISTS planner.ix_shot_location_plan_id_sequence;
ALTER TABLE planner.shot_location DROP CONSTRAINT IF EXISTS ck_shot_location_name_not_blank;
ALTER TABLE planner.shot_location DROP CONSTRAINT IF EXISTS ck_shot_location_sequence_positive;
ALTER TABLE planner.shot_location DROP CONSTRAINT IF EXISTS pk_shot_location;

ALTER TABLE planner.shot_location
    ADD CONSTRAINT pk_shot_location PRIMARY KEY (shot_location_id);

ALTER TABLE planner.shot_location
    ADD CONSTRAINT ck_shot_location_sequence_positive
        CHECK (sequence >= 1);

ALTER TABLE planner.shot_location
    ADD CONSTRAINT ck_shot_location_name_not_blank
        CHECK (btrim(location_name) <> '');

-- A setup may be under one location. If the location row is ever deleted, the
-- setup stays and has no location. `planner.delete_shot_location` does the same
-- in its own statement; this rule is the safety net.
ALTER TABLE planner.shot_setup
    ADD CONSTRAINT fk_shot_setup_shot_location
        FOREIGN KEY (shot_location_id) REFERENCES planner.shot_location (shot_location_id)
        ON DELETE SET NULL;

CREATE INDEX ix_shot_location_plan_id_sequence ON planner.shot_location (plan_id, sequence);

COMMENT ON TABLE planner.shot_location IS
    'A location on a plan''s shot list: a physical place the photographer will shoot at, which setups are grouped under, with its order on the list.';
