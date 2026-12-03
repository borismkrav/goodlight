-- Create `planner.plan_custom_image`, the hero picture a person uploaded for one plan.
--
-- One row holds the file the person uploaded for the plan's hero, the third
-- choice beside the city photo and the location photo (see
-- `planner.plan.photo_display_mode`). `PlanCustomImageService` shrinks every
-- upload so its longer side is at most 2048 pixels and saves it as JPEG before
-- it is stored, keeping the picture's own aspect ratio. Every row therefore has
-- the same format and no content type column is needed. A plan has at most one
-- custom image, and replacing it overwrites the row.
--
-- The picture lives in its own table and not as a column on `planner.plan`,
-- because every plan stored function returns the whole plan row. A column there
-- would send the image bytes with every plans list. Here the bytes are read only
-- by `planner.get_plan_custom_image`, which the image route calls.
-- `updated_at` is when the picture was last uploaded. The view
-- `planner.plans_with_current_pairing` carries it as `custom_image_updated_at`,
-- and the API puts it in the picture's URL, so a new upload gets a new URL and
-- the browser does not show an old cached copy. The primary key is in
-- `R__planner.plan_custom_image.sql`; the foreign key to `planner.plan` is in
-- `R__planner.plan.sql`, next to the primary key it depends on.

CREATE TABLE IF NOT EXISTS planner.plan_custom_image (
    plan_id      UUID                     NOT NULL,
    image_bytes  BYTEA                    NOT NULL,
    updated_at   TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
