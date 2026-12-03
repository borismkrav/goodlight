-- Constraints for `planner.shot_plan_gear`.
--
-- The versioned script creates the columns only. The primary key, the check,
-- and the index live here. The foreign key to `planner.shot` is in
-- `R__planner.shot.sql` and the one to `planner.plan_gear` is in
-- `R__planner.plan_gear.sql`, next to the primary keys they depend on.
--
-- A shot may plan a kit item that is accepted or still suggested, never a
-- removed one. When a kit item's status becomes `removed`, the trigger
-- `tr_plan_gear_delete_shot_plan_gear_on_remove`
-- (`R__planner.delete_shot_plan_gear_of_removed_plan_gear.sql`) deletes its
-- rows here.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Each
-- constraint is dropped and added again, so the definitions below are the
-- ones in the database after every run.

DROP INDEX IF EXISTS planner.ix_shot_plan_gear_plan_gear_id;
ALTER TABLE planner.shot_plan_gear DROP CONSTRAINT IF EXISTS ck_shot_plan_gear_sequence_positive;
ALTER TABLE planner.shot_plan_gear DROP CONSTRAINT IF EXISTS pk_shot_plan_gear;

-- A kit item is on a shot at most once.
ALTER TABLE planner.shot_plan_gear
    ADD CONSTRAINT pk_shot_plan_gear PRIMARY KEY (shot_id, plan_gear_id);

ALTER TABLE planner.shot_plan_gear
    ADD CONSTRAINT ck_shot_plan_gear_sequence_positive CHECK (sequence >= 1);

-- The primary key starts with `shot_id`, so it serves a shot's items. This
-- index serves the other direction: finding every shot that uses one kit item,
-- to count them before an item is removed and to delete the rows when it is.
CREATE INDEX ix_shot_plan_gear_plan_gear_id
    ON planner.shot_plan_gear (plan_gear_id);

COMMENT ON TABLE planner.shot_plan_gear IS
    'The kit items planned for each shot: one row per pair of shot and kit item, with the place of the item in the shot''s list.';
