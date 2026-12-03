-- Constraints for `planner.person`.
--
-- The versioned script creates the columns only. The primary key and the checks
-- live here, together with the foreign keys that point at this table:
-- `fk_plan_person`, `fk_session_person`, `fk_person_gear_person`,
-- `fk_person_photo_person`, `fk_contact_channel_person`, and
-- `fk_participant_owner_person`. Dropping `pk_person` removes those
-- keys, so they are dropped and added again in this file.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

ALTER TABLE planner.participant DROP CONSTRAINT IF EXISTS fk_participant_owner_person;
ALTER TABLE planner.contact_channel DROP CONSTRAINT IF EXISTS fk_contact_channel_person;
ALTER TABLE planner.person_photo DROP CONSTRAINT IF EXISTS fk_person_photo_person;
ALTER TABLE planner.person_gear DROP CONSTRAINT IF EXISTS fk_person_gear_person;
ALTER TABLE planner.session DROP CONSTRAINT IF EXISTS fk_session_person;
ALTER TABLE planner.plan DROP CONSTRAINT IF EXISTS fk_plan_person;
ALTER TABLE planner.person DROP CONSTRAINT IF EXISTS ck_person_units;
ALTER TABLE planner.person DROP CONSTRAINT IF EXISTS ck_person_theme_colors;
ALTER TABLE planner.person DROP CONSTRAINT IF EXISTS ck_person_font_preference;
ALTER TABLE planner.person DROP CONSTRAINT IF EXISTS ck_person_theme_preference;
ALTER TABLE planner.person DROP CONSTRAINT IF EXISTS ck_person_agent_name;
ALTER TABLE planner.person DROP CONSTRAINT IF EXISTS ck_person_home_city;
ALTER TABLE planner.person DROP CONSTRAINT IF EXISTS ck_person_genres;
ALTER TABLE planner.person DROP CONSTRAINT IF EXISTS ck_person_level;
ALTER TABLE planner.person DROP CONSTRAINT IF EXISTS pk_person;

ALTER TABLE planner.person
    ADD CONSTRAINT pk_person PRIMARY KEY (person_id);

ALTER TABLE planner.person
    ADD CONSTRAINT ck_person_level
        CHECK (level IN ('hobbyist', 'beginner', 'mid', 'professional'));

-- `<@` means "is contained in": every genre the person stores must be one
-- of the subjects listed here.
ALTER TABLE planner.person
    ADD CONSTRAINT ck_person_genres
        CHECK (
            genres <@ ARRAY[
                'portrait',
                'fashion',
                'editorial',
                'lifestyle',
                'wildlife',
                'nature',
                'landscapes',
                'sky'
            ]::text[]
        );

-- A home city is stored whole or not at all: a locality with no country
-- could name a place in any country. `administrative_area_level_1` may stay
-- null, because some countries have no state or province for a city.
ALTER TABLE planner.person
    ADD CONSTRAINT ck_person_home_city
        CHECK ((locality IS NULL) = (country IS NULL));

-- The agent name is shown in every session header, so it cannot be blank, and
-- 40 characters is the most the header has room for. The API trims the name
-- and checks the same limit before it gets here.
ALTER TABLE planner.person
    ADD CONSTRAINT ck_person_agent_name
        CHECK (btrim(agent_name) <> '' AND char_length(agent_name) <= 40);

-- `system` follows the operating system's light or dark setting; the other
-- two pin one theme. The frontend reads exactly these three words.
ALTER TABLE planner.person
    ADD CONSTRAINT ck_person_theme_preference
        CHECK (theme_preference IN ('system', 'light', 'dark'));

-- `system` uses the operating system's own font; every other value is a web
-- font the page loads. The first group are plain sans-serif fonts, and the
-- rest each look clearly different while staying easy to read: a rounded
-- sans, a grotesque, a monospace, a slab serif, an editorial serif, a book
-- serif, and three handwriting fonts. The frontend has one font rule for
-- each of these words.
ALTER TABLE planner.person
    ADD CONSTRAINT ck_person_font_preference
        CHECK (
            font_preference IN (
                'geist',
                'inter',
                'ibm_plex_sans',
                'atkinson_hyperlegible',
                'space_grotesk',
                'lexend',
                'nunito',
                'quicksand',
                'josefin_sans',
                'bricolage_grotesque',
                'dm_mono',
                'geist_mono',
                'playfair_display',
                'fraunces',
                'lora',
                'roboto_slab',
                'shantell_sans',
                'playpen_sans',
                'caveat',
                'system'
            )
        );

-- Each theme color is null (not chosen) or a lowercase `#rrggbb` hex value,
-- the form the browser's color input produces. The frontend reads these
-- values to build the app's palette, so a value in any other form would
-- break the whole app's colors.
ALTER TABLE planner.person
    ADD CONSTRAINT ck_person_theme_colors
        CHECK (
            (theme_primary_color IS NULL OR theme_primary_color ~ '^#[0-9a-f]{6}$')
            AND (theme_secondary_color IS NULL OR theme_secondary_color ~ '^#[0-9a-f]{6}$')
            AND (theme_tertiary_color IS NULL OR theme_tertiary_color ~ '^#[0-9a-f]{6}$')
            AND (theme_neutral_color IS NULL OR theme_neutral_color ~ '^#[0-9a-f]{6}$')
        );

-- The temperature is shown in one of two scales and the distance in one of
-- two systems. The frontend converts the forecast's Celsius, km/h and
-- kilometers into these, so it reads exactly these words.
ALTER TABLE planner.person
    ADD CONSTRAINT ck_person_units
        CHECK (
            temperature_unit IN ('celsius', 'fahrenheit')
            AND distance_unit IN ('kilometers', 'miles')
        );

ALTER TABLE planner.plan
    ADD CONSTRAINT fk_plan_person
        FOREIGN KEY (person_id) REFERENCES planner.person (person_id);

-- Deleting a person deletes their sessions, and through `fk_message_session` their
-- session turns.
ALTER TABLE planner.session
    ADD CONSTRAINT fk_session_person
        FOREIGN KEY (person_id) REFERENCES planner.person (person_id)
        ON DELETE CASCADE;

ALTER TABLE planner.person_gear
    ADD CONSTRAINT fk_person_gear_person
        FOREIGN KEY (person_id) REFERENCES planner.person (person_id);

-- Deleting a person deletes their photo, which has no use without them.
ALTER TABLE planner.person_photo
    ADD CONSTRAINT fk_person_photo_person
        FOREIGN KEY (person_id) REFERENCES planner.person (person_id)
        ON DELETE CASCADE;

-- Deleting a person deletes the ways to contact them, which have no use
-- without them.
ALTER TABLE planner.contact_channel
    ADD CONSTRAINT fk_contact_channel_person
        FOREIGN KEY (person_id) REFERENCES planner.person (person_id)
        ON DELETE CASCADE;

-- Deleting a person deletes the contacts they saved, which have no use without
-- their owner. Their places on plans, and their ways to be reached, go with
-- them through `fk_plan_participant_participant` and
-- `fk_contact_channel_participant`.
ALTER TABLE planner.participant
    ADD CONSTRAINT fk_participant_owner_person
        FOREIGN KEY (owner_person_id) REFERENCES planner.person (person_id)
        ON DELETE CASCADE;

COMMENT ON TABLE planner.person IS 'One row per person who uses the app.';
