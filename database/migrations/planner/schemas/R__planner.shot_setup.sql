-- Constraints for `planner.shot_setup`.
--
-- The versioned script creates the columns only. The primary key, the checks,
-- and the index live here. The foreign key to `planner.plan` is in
-- `R__planner.plan.sql`, next to the primary key it depends on.
--
-- `fk_shot_shot_setup` and `fk_timeline_entry_shot_setup` point at
-- `pk_shot_setup`, and dropping a primary key removes every foreign key that references it. Keeping those foreign keys
-- in this file means one run drops and re-creates them with the primary key. If
-- one lived in another repeatable file, an edit here would remove it and Flyway
-- would not re-run that other file.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Each
-- constraint is dropped and added again, so the definitions below are the
-- ones in the database after every run.

ALTER TABLE planner.timeline_entry DROP CONSTRAINT IF EXISTS fk_timeline_entry_shot_setup;
ALTER TABLE planner.shot DROP CONSTRAINT IF EXISTS fk_shot_shot_setup;
DROP INDEX IF EXISTS planner.ix_shot_setup_plan_id_sequence;
ALTER TABLE planner.shot_setup DROP CONSTRAINT IF EXISTS ck_shot_setup_name_not_blank;
ALTER TABLE planner.shot_setup DROP CONSTRAINT IF EXISTS ck_shot_setup_sequence_positive;
ALTER TABLE planner.shot_setup DROP CONSTRAINT IF EXISTS pk_shot_setup;

ALTER TABLE planner.shot_setup
    ADD CONSTRAINT pk_shot_setup PRIMARY KEY (shot_setup_id);

-- A shot may be in one setup. If the setup row is ever deleted, the shot stays
-- and becomes unassigned. `planner.delete_shot_setup` also numbers those shots
-- after the plan's other unassigned shots; this rule is the safety net.
ALTER TABLE planner.shot
    ADD CONSTRAINT fk_shot_shot_setup
        FOREIGN KEY (shot_setup_id) REFERENCES planner.shot_setup (shot_setup_id)
        ON DELETE SET NULL;

-- A `shot_setup` block on the schedule is the setup's place on the shoot day, so
-- it goes with the setup if the setup row is deleted. The setup's shots stay.
ALTER TABLE planner.timeline_entry
    ADD CONSTRAINT fk_timeline_entry_shot_setup
        FOREIGN KEY (shot_setup_id) REFERENCES planner.shot_setup (shot_setup_id)
        ON DELETE CASCADE;

ALTER TABLE planner.shot_setup
    ADD CONSTRAINT ck_shot_setup_sequence_positive
        CHECK (sequence >= 1);

ALTER TABLE planner.shot_setup
    ADD CONSTRAINT ck_shot_setup_name_not_blank
        CHECK (btrim(setup_name) <> '');

CREATE INDEX ix_shot_setup_plan_id_sequence ON planner.shot_setup (plan_id, sequence);

COMMENT ON TABLE planner.shot_setup IS
    'A setup on a plan''s shot list: one arrangement of light, camera, and background that several shots share, with an optional location and its order on the list.';
