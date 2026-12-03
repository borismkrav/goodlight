-- Constraints for `planner.participant`.
--
-- The versioned script creates the columns only. The primary key, the checks,
-- the index, and the foreign keys from the tables that belong to a participant
-- live here so a constraint can change by editing this file. The foreign key
-- from this table to `planner.person` is in `R__planner.person.sql`, next to
-- the primary key it depends on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Each
-- constraint is dropped and added again, so the definitions below are the
-- ones in the database after every run.
--
-- `fk_contact_channel_participant` and `fk_plan_participant_participant` point
-- at `pk_participant`, and dropping a primary key removes every foreign key
-- that references it. Keeping those foreign keys in this file means one run
-- drops and re-creates them with the primary key. Drops go in reverse
-- dependency order and adds in forward order.

ALTER TABLE planner.plan_participant DROP CONSTRAINT IF EXISTS fk_plan_participant_participant;
ALTER TABLE planner.contact_channel DROP CONSTRAINT IF EXISTS fk_contact_channel_participant;
ALTER TABLE planner.participant DROP CONSTRAINT IF EXISTS ck_participant_photo_columns_together;
ALTER TABLE planner.participant DROP CONSTRAINT IF EXISTS ck_participant_notes_json_size;
ALTER TABLE planner.participant DROP CONSTRAINT IF EXISTS ck_participant_notes_text_length;
ALTER TABLE planner.participant DROP CONSTRAINT IF EXISTS ck_participant_display_name;
ALTER TABLE planner.participant DROP CONSTRAINT IF EXISTS ck_participant_has_first_or_last_name;
ALTER TABLE planner.participant DROP CONSTRAINT IF EXISTS ck_participant_last_name;
ALTER TABLE planner.participant DROP CONSTRAINT IF EXISTS ck_participant_first_name;
ALTER TABLE planner.participant DROP CONSTRAINT IF EXISTS pk_participant;
DROP INDEX IF EXISTS planner.ix_participant_owner_person_id;

ALTER TABLE planner.participant
    ADD CONSTRAINT pk_participant PRIMARY KEY (participant_id);

-- A name that is present is not blank, not padded with spaces, and at most 100
-- characters. The API trims a name and turns a blank one into null before it
-- gets here, so a blank or padded value means a caller skipped the API.
ALTER TABLE planner.participant
    ADD CONSTRAINT ck_participant_first_name
        CHECK (
            first_name IS NULL
            OR (first_name <> '' AND first_name = btrim(first_name) AND char_length(first_name) <= 100)
        );

ALTER TABLE planner.participant
    ADD CONSTRAINT ck_participant_last_name
        CHECK (
            last_name IS NULL
            OR (last_name <> '' AND last_name = btrim(last_name) AND char_length(last_name) <= 100)
        );

-- A participant needs a first name or a last name, so a contact is never a
-- blank card. `display_name` is not counted: a nickname alone does not say who
-- the person is. The two checks above guarantee that a name that is not null
-- is not blank, so "not null" is enough here.
ALTER TABLE planner.participant
    ADD CONSTRAINT ck_participant_has_first_or_last_name
        CHECK (first_name IS NOT NULL OR last_name IS NOT NULL);

ALTER TABLE planner.participant
    ADD CONSTRAINT ck_participant_display_name
        CHECK (
            display_name IS NULL
            OR (display_name <> '' AND display_name = btrim(display_name) AND char_length(display_name) <= 100)
        );

-- The caps keep one contact's notes from growing without limit. The app
-- enforces the same numbers on `ParticipantEntry`, so the screen gets a 422 it
-- can show before the database refuses. The editor state is much larger than
-- its text, because every formatted run is an object with its own keys, so it
-- has its own cap.
ALTER TABLE planner.participant
    ADD CONSTRAINT ck_participant_notes_text_length
        CHECK (char_length(notes_text) <= 10000);

ALTER TABLE planner.participant
    ADD CONSTRAINT ck_participant_notes_json_size
        CHECK (notes_json IS NULL OR octet_length(notes_json::text) <= 100000);

-- A photo is its bytes and the time they were uploaded, or neither. The photo
-- URL is built from `photo_updated_at`, so bytes without a time would be a
-- photo no avatar ever asks for, and a time without bytes would be a URL that
-- answers 404.
ALTER TABLE planner.participant
    ADD CONSTRAINT ck_participant_photo_columns_together
        CHECK ((photo_bytes IS NULL) = (photo_updated_at IS NULL));

-- The Contacts page lists one person's participants, so the owner is the
-- lookup column.
CREATE INDEX ix_participant_owner_person_id ON planner.participant (owner_person_id);

-- Deleting a participant removes the person from every plan, and removes their
-- ways to be reached, which have no use without them. The Contacts page warns
-- about the plans before it deletes.
ALTER TABLE planner.contact_channel
    ADD CONSTRAINT fk_contact_channel_participant
        FOREIGN KEY (participant_id) REFERENCES planner.participant (participant_id)
        ON DELETE CASCADE;

ALTER TABLE planner.plan_participant
    ADD CONSTRAINT fk_plan_participant_participant
        FOREIGN KEY (participant_id) REFERENCES planner.participant (participant_id)
        ON DELETE CASCADE;

COMMENT ON TABLE planner.participant IS
    'One person in a photographer''s contact list, such as a model, client, or assistant: optional names, an optional avatar photo, notes, and an archive flag. Owned by one planner.person.';
