-- Create `planner.person_photo`, the profile photo of a person, at most one per person.
--
-- The photo lives in its own table and not as a column on `planner.person`,
-- because every person stored function returns the whole person row. A
-- column there would send the image bytes with every profile lookup, such as
-- the home page's profile list, even though only the avatar image needs them.
-- Here the bytes are read only by `planner.get_person_photo`.
--
-- `image_bytes` is the photo as a JPEG file. `UserService` crops every upload
-- to a centered square and re-encodes it as JPEG before it is stored, so
-- every row has the same format and no content type column is needed.
-- `updated_at` is when the photo was last uploaded. The API puts it in the
-- photo URL, so a new upload gets a new URL and the browser does not show an
-- old cached copy. The primary key and the comment are in
-- `R__planner.person_photo.sql`; the foreign key to `planner.person` is in
-- `R__planner.person.sql`.

CREATE TABLE IF NOT EXISTS planner.person_photo (
    person_id    UUID                     NOT NULL,
    image_bytes  BYTEA                    NOT NULL,
    updated_at   TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
