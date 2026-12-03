-- Constraints for `planner.contact_channel`.
--
-- The versioned script creates the columns only. The primary key, the
-- unique keys, and the checks live here. The foreign key to `planner.person`
-- is in `R__planner.person.sql`, next to `pk_person`, and the foreign key to
-- `planner.participant` is in `R__planner.participant.sql`, next to
-- `pk_participant`, which each depends on.
--
-- A row belongs to either a person or a participant, never both, so the two
-- unique keys each cover one owner: an address cannot be added twice to the
-- same person, or twice to the same participant. Postgres treats a null as
-- different from every value in a unique key, so a row owned by a participant
-- (null `person_id`) never collides with one owned by a person.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

ALTER TABLE planner.contact_channel DROP CONSTRAINT IF EXISTS ck_contact_channel_email_lowercase;
ALTER TABLE planner.contact_channel DROP CONSTRAINT IF EXISTS ck_contact_channel_phone_e164;
ALTER TABLE planner.contact_channel DROP CONSTRAINT IF EXISTS ck_contact_channel_contact_address;
ALTER TABLE planner.contact_channel DROP CONSTRAINT IF EXISTS ck_contact_channel_channel_type;
ALTER TABLE planner.contact_channel DROP CONSTRAINT IF EXISTS ck_contact_channel_exactly_one_owner;
ALTER TABLE planner.contact_channel DROP CONSTRAINT IF EXISTS uq_contact_channel_participant_contact_address;
ALTER TABLE planner.contact_channel DROP CONSTRAINT IF EXISTS uq_contact_channel_person_contact_address;
ALTER TABLE planner.contact_channel DROP CONSTRAINT IF EXISTS pk_contact_channel;

ALTER TABLE planner.contact_channel
    ADD CONSTRAINT pk_contact_channel PRIMARY KEY (contact_channel_id);

-- A person cannot add the same address twice. The API raises a clear error
-- when this key refuses an insert or an edit.
ALTER TABLE planner.contact_channel
    ADD CONSTRAINT uq_contact_channel_person_contact_address UNIQUE (person_id, contact_address);

-- A participant cannot have the same address twice either. The API removes a
-- repeated address from a participant's list before it gets here, so this key
-- is a second guard.
ALTER TABLE planner.contact_channel
    ADD CONSTRAINT uq_contact_channel_participant_contact_address UNIQUE (participant_id, contact_address);

-- A channel belongs to exactly one owner: a person (an app user's own contact
-- details) or a participant (a contact in someone's contact list).
ALTER TABLE planner.contact_channel
    ADD CONSTRAINT ck_contact_channel_exactly_one_owner
        CHECK ((person_id IS NULL) <> (participant_id IS NULL));

-- `email` is checked as an email address. `phone`, `mobile`, `whatsapp`, and
-- `signal` hold a phone number. Every other type is a social media handle or
-- a website, typed freely by the person. The frontend has one label and one
-- icon for each of these words, and the API has the same list.
ALTER TABLE planner.contact_channel
    ADD CONSTRAINT ck_contact_channel_channel_type
        CHECK (
            channel_type IN (
                'email',
                'phone',
                'mobile',
                'whatsapp',
                'signal',
                'website',
                'instagram',
                'threads',
                'tiktok',
                'x',
                'bluesky',
                'facebook',
                'linkedin',
                'youtube',
                'vimeo',
                'behance',
                'flickr',
                'five_hundred_px',
                'vsco',
                'pinterest',
                'snapchat',
                'telegram'
            )
        );

-- The API trims the address before it gets here, so a blank or padded value
-- means a caller skipped the API.
ALTER TABLE planner.contact_channel
    ADD CONSTRAINT ck_contact_channel_contact_address
        CHECK (contact_address <> '' AND contact_address = btrim(contact_address));

-- A phone number is stored in E.164 form: `+`, a country code that does not
-- start with 0, and at most 15 digits in all. The API checks the number
-- against real numbering plans with the `phonenumbers` library; this check
-- only stops a number in another form from slipping past the unique key.
ALTER TABLE planner.contact_channel
    ADD CONSTRAINT ck_contact_channel_phone_e164
        CHECK (
            channel_type NOT IN ('phone', 'mobile', 'whatsapp', 'signal')
            OR contact_address ~ '^\+[1-9][0-9]{1,14}$'
        );

-- Email addresses are stored in lowercase, so the unique key sees two
-- spellings of one address as the same value.
ALTER TABLE planner.contact_channel
    ADD CONSTRAINT ck_contact_channel_email_lowercase
        CHECK (channel_type <> 'email' OR contact_address = lower(contact_address));

COMMENT ON TABLE planner.contact_channel IS
    'The ways a person or a participant can be reached: one row per email, phone number, website, or social media handle. A row belongs to exactly one of the two.';
