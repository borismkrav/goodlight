-- Constraints for `planner.shoot_schedule_location`.
--
-- The versioned script creates the columns only. The primary key, the checks,
-- and the two unique indexes live here so a constraint can change by editing
-- this file. The foreign key to `planner.plan` lives in `R__planner.plan.sql`,
-- and the foreign keys to `planner.shoot_schedule` and `planner.shoot_location`
-- live in those tables' repeatable scripts, each next to the primary key it
-- points at.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

ALTER TABLE planner.shoot_schedule_location DROP CONSTRAINT IF EXISTS ck_shoot_schedule_location_approved_needs_location;
ALTER TABLE planner.shoot_schedule_location DROP CONSTRAINT IF EXISTS ck_shoot_schedule_location_plan_association;
ALTER TABLE planner.shoot_schedule_location DROP CONSTRAINT IF EXISTS pk_shoot_schedule_location;
DROP INDEX IF EXISTS planner.uq_shoot_schedule_location_current_per_plan;
DROP INDEX IF EXISTS planner.uq_shoot_schedule_location_pair;
DROP INDEX IF EXISTS planner.ix_shoot_schedule_location_plan_id;
DROP INDEX IF EXISTS planner.ix_shoot_schedule_location_shoot_location_id;

ALTER TABLE planner.shoot_schedule_location
    ADD CONSTRAINT pk_shoot_schedule_location PRIMARY KEY (shoot_schedule_location_id);

-- A plan shows one pairing: the `current` one. The partial unique index makes
-- "exactly one current pairing per plan" something the database enforces.
-- Changing which pairing is current goes through
-- `planner.set_current_shoot_schedule_location`, which demotes the old row
-- before it promotes the new one, because a unique index is checked on every
-- statement and cannot be deferred.
ALTER TABLE planner.shoot_schedule_location
    ADD CONSTRAINT ck_shoot_schedule_location_plan_association
        CHECK (plan_association IN ('current', 'previous'));

CREATE UNIQUE INDEX uq_shoot_schedule_location_current_per_plan
    ON planner.shoot_schedule_location (plan_id)
    WHERE plan_association = 'current';

-- The same schedule and location can be paired only once. A pairing with no
-- location yet is not covered, because a schedule can be scouted again.
CREATE UNIQUE INDEX uq_shoot_schedule_location_pair
    ON planner.shoot_schedule_location (shoot_schedule_id, shoot_location_id)
    WHERE shoot_location_id IS NOT NULL;

-- History reads every pairing of a plan, current and previous. The unique
-- index above covers only the current row, so this one covers the rest.
CREATE INDEX ix_shoot_schedule_location_plan_id
    ON planner.shoot_schedule_location (plan_id, created_at);

-- A location can be on several pairings. Deleting the location looks them up
-- by `shoot_location_id`.
CREATE INDEX ix_shoot_schedule_location_shoot_location_id
    ON planner.shoot_schedule_location (shoot_location_id);

-- A location can only be approved once it exists.
ALTER TABLE planner.shoot_schedule_location
    ADD CONSTRAINT ck_shoot_schedule_location_approved_needs_location
        CHECK (approved_at IS NULL OR shoot_location_id IS NOT NULL);

COMMENT ON TABLE planner.shoot_schedule_location IS
    'Pairs one shoot schedule with one shoot location. The current row is the one the plan shows; previous rows are history.';
