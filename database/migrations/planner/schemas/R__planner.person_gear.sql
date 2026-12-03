-- Constraints for `planner.person_gear`.
--
-- The versioned script creates the columns only. The primary key, the
-- checks, and the unique index live here. The foreign key to
-- `planner.person` is in `R__planner.person.sql` and the foreign key to
-- `gear.item` is in `R__gear.item.sql`, next to the keys they depend on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

ALTER TABLE planner.person_gear DROP CONSTRAINT IF EXISTS ck_person_gear_default_not_archived;
ALTER TABLE planner.person_gear DROP CONSTRAINT IF EXISTS ck_person_gear_quantity_positive;
ALTER TABLE planner.person_gear DROP CONSTRAINT IF EXISTS pk_person_gear;
DROP INDEX IF EXISTS planner.uq_person_gear_default_per_gear_type;

-- A person owns each item at most once. A second copy raises `quantity`.
ALTER TABLE planner.person_gear
    ADD CONSTRAINT pk_person_gear PRIMARY KEY (person_id, item_id);

ALTER TABLE planner.person_gear
    ADD CONSTRAINT ck_person_gear_quantity_positive
        CHECK (quantity >= 1);

-- An archived item counts as not owned, so it cannot be the default.
-- `planner.set_person_gear_archived` clears the flag when it archives.
ALTER TABLE planner.person_gear
    ADD CONSTRAINT ck_person_gear_default_not_archived
        CHECK (NOT (is_default AND is_archived));

-- A person has at most one default camera, one default lens, and one
-- default adapter. The partial unique index covers only the rows marked
-- default, so any number of rows can have `is_default = false`. Making a
-- different item the default must clear the old default first, because a
-- unique index is checked as each row changes and cannot be deferred.
CREATE UNIQUE INDEX uq_person_gear_default_per_gear_type
    ON planner.person_gear (person_id, gear_type)
    WHERE is_default;

COMMENT ON TABLE planner.person_gear IS
    'The gear a person owns: one row per person and catalog item, with a quantity, a default flag, and an archive flag.';
