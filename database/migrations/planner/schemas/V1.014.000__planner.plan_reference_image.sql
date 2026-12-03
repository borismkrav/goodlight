-- Create `planner.plan_reference_image`, the picture of an uploaded mood board reference.
--
-- One row holds the file the person uploaded for one reference in
-- `planner.plan_reference`. `PlanReferenceService` shrinks every upload so its
-- longer side is at most 2048 pixels and saves it as JPEG before it is stored,
-- so every row has the same format and no content type column is needed. The
-- picture can be replaced (`planner.replace_plan_reference_image`), and the
-- reference's `image_stored_at` then moves forward. The image URL carries that
-- time as its version, which is why the browser can cache one URL for a year.
--
-- `image_bytes` is read only by `planner.get_plan_reference_image`, which the
-- image route calls, so no list of references carries bytes. `updated_at` is
-- when the picture was stored. The primary key is in
-- `R__planner.plan_reference_image.sql`; the foreign key to
-- `planner.plan_reference` is in `R__planner.plan_reference.sql`, next to the
-- primary key it depends on.

CREATE TABLE IF NOT EXISTS planner.plan_reference_image (
    plan_reference_id UUID                     NOT NULL,
    image_bytes       BYTEA                    NOT NULL,
    updated_at        TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
