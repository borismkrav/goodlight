-- Constraints for `planner.person_photo`.
--
-- The versioned script creates the columns only. The primary key lives here.
-- The foreign key to `planner.person` is in `R__planner.person.sql`, next to
-- `pk_person`, which it depends on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

ALTER TABLE planner.person_photo DROP CONSTRAINT IF EXISTS pk_person_photo;

-- A person has at most one photo. A new upload replaces the row through
-- `ON CONFLICT (person_id)` in `planner.upsert_person_photo`.
ALTER TABLE planner.person_photo
    ADD CONSTRAINT pk_person_photo PRIMARY KEY (person_id);

COMMENT ON TABLE planner.person_photo IS 'The profile photo of a person, at most one per person.';
