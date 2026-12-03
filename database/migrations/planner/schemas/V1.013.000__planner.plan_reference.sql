-- Create `planner.plan_reference`, one mood board reference of a plan.
--
-- A reference is a picture the person uploads to show the look, the pose,
-- or the light they want. Its picture is a row in
-- `planner.plan_reference_image`, because the picture is the person's own file.
-- The app does not accept image links, so it never depends on someone else's site.
--
-- The picture lives in its own table, and not as a column here, for the same
-- reason `planner.person_photo` is separate from `planner.person`: every
-- list of a plan's references would otherwise carry every image's bytes, even
-- though only the `<img>` request for one tile needs them.
--
-- `caption` is the person's words about the reference, such as "soft window
-- light, no fill". Claude reads captions when it proposes shots or gear, which
-- is why an empty caption is stored as an empty string and not as null.
--
-- `image_width_px` and `image_height_px` are the size of the stored picture
-- (the JPEG in `planner.plan_reference_image`, after the app shrank it). They
-- live here, next to the caption, so the Moodboard tab can reserve the right
-- amount of space for every tile before any picture has loaded. Without them
-- the masonry layout would have to wait for each `<img>` to report its size,
-- and the tiles would jump around as the pictures arrive.
--
-- `plan_reference_folder_id` is the folder the reference is filed in, or null
-- while it is unsorted. `tags` are short lowercase labels the person adds to
-- filter the board, such as "golden hour" or "pose"; the API stores them
-- already cleaned (trimmed, lowercase, no repeats), so a filter can compare
-- them with plain equality.
--
-- `original_file_name` is the name of the file the person picked (such as
-- `IMG_4021.jpg`), without any folder path. The Moodboard tab compares it with
-- the names of newly picked files, so a second copy of the same file is caught
-- before it is added and the person can replace the old picture or keep both.
-- A reference with no known name (one the app stored before names were kept)
-- has an empty string, which never matches a picked file.
--
-- `image_stored_at` is when the reference's current picture was stored. It is
-- the version in the picture's URL (`PlanReference.image_url`): the picture
-- route lets the browser cache a URL for a year, so replacing a picture has to
-- change the URL, and this time changes with it. It starts equal to
-- `created_at` and moves forward each time the picture is replaced.
--
-- `sort_position` is the tile's place inside its folder (or inside the unsorted
-- pictures), counted from 1. `planner.insert_plan_reference_upload` gives a new
-- reference the next number among the unsorted pictures, and
-- `planner.set_plan_reference_arrangement` renumbers every group after a drag.
-- `updated_at` is when the caption or the tags last changed. The primary key,
-- the checks, and the index are in `R__planner.plan_reference.sql`; the foreign
-- key to `planner.plan` is in `R__planner.plan.sql`, and the one to
-- `planner.plan_reference_folder` is in `R__planner.plan_reference_folder.sql`,
-- next to the keys they depend on.

CREATE TABLE IF NOT EXISTS planner.plan_reference (
    plan_reference_id        UUID                     NOT NULL DEFAULT gen_random_uuid(),
    plan_id                  UUID                     NOT NULL,
    plan_reference_folder_id UUID                     NULL,
    caption                  TEXT                     NOT NULL DEFAULT '',
    tags                     TEXT[]                   NOT NULL DEFAULT '{}',
    original_file_name       TEXT                     NOT NULL DEFAULT '',
    image_width_px           INTEGER                  NOT NULL,
    image_height_px          INTEGER                  NOT NULL,
    sort_position            INTEGER                  NOT NULL,
    image_stored_at          TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
    created_at               TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
    updated_at               TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
