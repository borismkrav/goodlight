-- Constraints for `planner.plan_custom_image`.
--
-- The versioned script creates the columns only. The primary key lives here.
-- The foreign key to `planner.plan` is in `R__planner.plan.sql`, next to the
-- primary key it depends on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Each
-- constraint is dropped and added again, so the definitions below are the
-- ones in the database after every run.

ALTER TABLE planner.plan_custom_image DROP CONSTRAINT IF EXISTS pk_plan_custom_image;

-- A plan has at most one custom image: the plan id is the key, so a new upload
-- overwrites the row through `ON CONFLICT ON CONSTRAINT pk_plan_custom_image`
-- in `planner.upsert_plan_custom_image`.
ALTER TABLE planner.plan_custom_image
    ADD CONSTRAINT pk_plan_custom_image PRIMARY KEY (plan_id);

COMMENT ON TABLE planner.plan_custom_image IS
    'The hero picture a person uploaded for one plan, as a JPEG whose longer side is at most 2048 pixels. Only the image route reads the bytes.';
