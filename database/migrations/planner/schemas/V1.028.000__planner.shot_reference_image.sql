-- Create `planner.shot_reference_image`, the reference picture of one shot.
--
-- One row holds the file the person uploaded as the example picture for one
-- shot in `planner.shot`. `ShotService` shrinks every upload so its longer
-- side is at most 2048 pixels and saves it as JPEG before it is stored, so
-- every row has the same format and no content type column is needed. A shot
-- has at most one picture. Replacing it overwrites the row and sets
-- `planner.shot.reference_image_updated_at`, which is part of the picture's
-- address, so the browser fetches the new bytes.
--
-- `image_bytes` is read only by `planner.get_shot_reference_image`, which the
-- image route calls, so no list of shots carries bytes. This is the same
-- layout as `planner.plan_reference_image`. The primary key is in
-- `R__planner.shot_reference_image.sql`; the foreign key to `planner.shot` is
-- in `R__planner.shot.sql`, next to the primary key it depends on.

CREATE TABLE IF NOT EXISTS planner.shot_reference_image (
    shot_id      UUID                     NOT NULL,
    image_bytes  BYTEA                    NOT NULL,
    updated_at   TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
