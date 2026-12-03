-- Add `source_url` to `planner.plan_reference`, the page a reference was saved from.
--
-- A reference is still always a stored copy of a picture: the bytes live in
-- `planner.plan_reference_image`, so the board never depends on someone else's
-- site staying online. `source_url` records where the copy came from. The
-- Pinterest panel fills it with the pin's page (`https://www.pinterest.com/pin/...`)
-- so the details dialog can link back to the pin and the person can credit it.
-- A picture the person uploaded from their own computer has no source page, so
-- the column is an empty string for it, the same way `caption` and
-- `original_file_name` are. Rows that exist already get the empty default.

ALTER TABLE planner.plan_reference
    ADD COLUMN IF NOT EXISTS source_url TEXT NOT NULL DEFAULT '';
