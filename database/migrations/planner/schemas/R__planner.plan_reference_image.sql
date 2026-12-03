-- Constraints for `planner.plan_reference_image`.
--
-- The versioned script creates the columns only. The primary key lives here.
-- The foreign key to `planner.plan_reference` is in
-- `R__planner.plan_reference.sql`, next to the primary key it depends on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

ALTER TABLE planner.plan_reference_image DROP CONSTRAINT IF EXISTS pk_plan_reference_image;

-- A reference has at most one picture.
ALTER TABLE planner.plan_reference_image
    ADD CONSTRAINT pk_plan_reference_image PRIMARY KEY (plan_reference_id);

COMMENT ON TABLE planner.plan_reference_image IS
    'The picture of an uploaded mood board reference, as a JPEG whose longer side is at most 2048 pixels.';
