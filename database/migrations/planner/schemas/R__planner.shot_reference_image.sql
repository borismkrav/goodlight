-- Constraints for `planner.shot_reference_image`.
--
-- The versioned script creates the columns only. The primary key lives here.
-- The foreign key to `planner.shot` is in `R__planner.shot.sql`, next to the
-- primary key it depends on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Each
-- constraint is dropped and added again, so the definitions below are the
-- ones in the database after every run.

ALTER TABLE planner.shot_reference_image DROP CONSTRAINT IF EXISTS pk_shot_reference_image;

-- One picture per shot: the shot id is the key, so a replacement overwrites
-- the row.
ALTER TABLE planner.shot_reference_image
    ADD CONSTRAINT pk_shot_reference_image PRIMARY KEY (shot_id);

COMMENT ON TABLE planner.shot_reference_image IS
    'The reference picture of one shot, stored as a JPEG. Only the image route reads the bytes.';
