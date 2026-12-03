-- Constraints for `planner.shoot_location`.
--
-- The versioned script creates the columns only. The primary key lives here so
-- it can change by editing this file. The foreign key to `planner.plan` lives
-- in `R__planner.plan.sql` next to that table's primary key. The foreign key
-- from `planner.shoot_schedule_location` lives here, next to the primary key
-- it points at, so dropping and re-creating the key re-creates the foreign
-- key in the same run.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

ALTER TABLE planner.shoot_schedule_location DROP CONSTRAINT IF EXISTS fk_shoot_schedule_location_shoot_location;
ALTER TABLE planner.shoot_location DROP CONSTRAINT IF EXISTS pk_shoot_location;
DROP INDEX IF EXISTS planner.ix_shoot_location_plan_id;

ALTER TABLE planner.shoot_location
    ADD CONSTRAINT pk_shoot_location PRIMARY KEY (shoot_location_id);

-- Deleting a plan deletes its locations by `plan_id`.
CREATE INDEX ix_shoot_location_plan_id
    ON planner.shoot_location (plan_id);

ALTER TABLE planner.shoot_schedule_location
    ADD CONSTRAINT fk_shoot_schedule_location_shoot_location
        FOREIGN KEY (shoot_location_id) REFERENCES planner.shoot_location (shoot_location_id);

COMMENT ON TABLE planner.shoot_location IS
    'One place the user picked from the location cards. Created on approval, so a row is always a real place.';
