-- Constraints for `planner.plan`.
--
-- The versioned script creates the columns only. The primary key, the checks,
-- the index, and the foreign keys from the tables that belong to a plan live
-- here so a constraint can change by editing this file. The foreign key from
-- this table to `planner.person` is in `R__planner.person.sql`, next to the
-- primary key it depends on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Each
-- constraint is dropped and added again, so the definitions below are the
-- ones in the database after every run.
--
-- `fk_location_option_plan`, `fk_session_plan`, `fk_shoot_schedule_plan`,
-- `fk_shoot_location_plan`, `fk_shoot_schedule_location_plan`,
-- `fk_plan_gear_plan`, `fk_shot_plan`, `fk_shot_location_plan`,
-- `fk_shot_setup_plan`, `fk_plan_note_plan`, `fk_plan_reference_plan`,
-- `fk_plan_reference_folder_plan`, `fk_plan_custom_image_plan`,
-- `fk_timeline_entry_plan`, and
-- `fk_plan_participant_plan` point at `pk_plan`,
-- and dropping a primary key removes every foreign key that references it.
-- Keeping those foreign keys in this file means one run drops and re-creates
-- them with the primary key. If one lived in another repeatable file, an edit
-- here would remove it and Flyway would not re-run that other file. Drops go
-- in reverse dependency order and adds in forward order.

ALTER TABLE planner.plan_participant DROP CONSTRAINT IF EXISTS fk_plan_participant_plan;
ALTER TABLE planner.plan_note DROP CONSTRAINT IF EXISTS fk_plan_note_plan;
ALTER TABLE planner.shot DROP CONSTRAINT IF EXISTS fk_shot_plan;
ALTER TABLE planner.shot_setup DROP CONSTRAINT IF EXISTS fk_shot_setup_plan;
ALTER TABLE planner.shot_location DROP CONSTRAINT IF EXISTS fk_shot_location_plan;
ALTER TABLE planner.plan_reference DROP CONSTRAINT IF EXISTS fk_plan_reference_plan;
ALTER TABLE planner.plan_reference_folder DROP CONSTRAINT IF EXISTS fk_plan_reference_folder_plan;
ALTER TABLE planner.plan_custom_image DROP CONSTRAINT IF EXISTS fk_plan_custom_image_plan;
ALTER TABLE planner.timeline_entry DROP CONSTRAINT IF EXISTS fk_timeline_entry_plan;
ALTER TABLE planner.plan_gear DROP CONSTRAINT IF EXISTS fk_plan_gear_plan;
ALTER TABLE planner.shoot_schedule_location DROP CONSTRAINT IF EXISTS fk_shoot_schedule_location_plan;
ALTER TABLE planner.shoot_location DROP CONSTRAINT IF EXISTS fk_shoot_location_plan;
ALTER TABLE planner.shoot_schedule DROP CONSTRAINT IF EXISTS fk_shoot_schedule_plan;
ALTER TABLE planner.session DROP CONSTRAINT IF EXISTS fk_session_plan;
ALTER TABLE planner.location_option DROP CONSTRAINT IF EXISTS fk_location_option_plan;
ALTER TABLE planner.plan DROP CONSTRAINT IF EXISTS ck_plan_description_revision_positive;
ALTER TABLE planner.plan DROP CONSTRAINT IF EXISTS ck_plan_description_json_size;
ALTER TABLE planner.plan DROP CONSTRAINT IF EXISTS ck_plan_description_text_length;
ALTER TABLE planner.plan DROP CONSTRAINT IF EXISTS ck_plan_photo_display_mode;
ALTER TABLE planner.plan DROP CONSTRAINT IF EXISTS ck_plan_status;
ALTER TABLE planner.plan DROP CONSTRAINT IF EXISTS pk_plan;
DROP INDEX IF EXISTS planner.ix_plan_person_id;

ALTER TABLE planner.plan
    ADD CONSTRAINT pk_plan PRIMARY KEY (plan_id);

-- Every plan read for a person (`planner.list_plans`, `planner.find_plans`)
-- keeps the rows whose `person_id` matches. The index lets Postgres go straight
-- to that person's plans and not scan every person's rows, which matters once
-- the table holds many people with hundreds of plans each.
CREATE INDEX ix_plan_person_id
    ON planner.plan (person_id);

-- `shoot_schedule` means the user is giving or correcting the schedule.
-- `location_scouting` means the schedule is confirmed and a location is being
-- picked, including while the card search runs. `draft_submitted` means the
-- location cards are ready for the user. The step inside `shoot_schedule` is
-- `planner.shoot_schedule.shoot_schedule_status`. Postgres rejects any other
-- value.
ALTER TABLE planner.plan
    ADD CONSTRAINT ck_plan_status
        CHECK (plan_status IN (
            'shoot_schedule',
            'location_scouting',
            'draft_submitted',
            'approved',
            'failed'
        ));

-- The hero photo is the city's, the chosen location's, the picture the
-- person uploaded (`planner.plan_custom_image`), or `default`, the placeholder
-- with no photo. Postgres rejects any other value.
ALTER TABLE planner.plan
    ADD CONSTRAINT ck_plan_photo_display_mode
        CHECK (photo_display_mode IN ('city', 'location', 'custom', 'default'));

-- The caps keep one description from growing without limit. The app enforces the
-- same numbers on `PlanDescriptionUpdate`, so the screen gets a 422 it can show
-- before the database refuses. The editor state is much larger than its text,
-- because every formatted run is an object with its own keys, so it has its own
-- cap.
ALTER TABLE planner.plan
    ADD CONSTRAINT ck_plan_description_text_length
        CHECK (char_length(description_text) <= 10000);

ALTER TABLE planner.plan
    ADD CONSTRAINT ck_plan_description_json_size
        CHECK (description_json IS NULL OR octet_length(description_json::text) <= 100000);

ALTER TABLE planner.plan
    ADD CONSTRAINT ck_plan_description_revision_positive
        CHECK (description_revision >= 1);

ALTER TABLE planner.location_option
    ADD CONSTRAINT fk_location_option_plan
        FOREIGN KEY (plan_id) REFERENCES planner.plan (plan_id);

-- Deleting a plan deletes its sessions, and through `fk_message_session` their session
-- turns, so removing a plan does not leave orphan sessions or messages behind.
ALTER TABLE planner.session
    ADD CONSTRAINT fk_session_plan
        FOREIGN KEY (plan_id) REFERENCES planner.plan (plan_id)
        ON DELETE CASCADE;

-- Schedules, locations, and pairings belong to one plan and are removed with
-- it by `planner.delete_plan`, which deletes them in the same statement.
ALTER TABLE planner.shoot_schedule
    ADD CONSTRAINT fk_shoot_schedule_plan
        FOREIGN KEY (plan_id) REFERENCES planner.plan (plan_id);

ALTER TABLE planner.shoot_location
    ADD CONSTRAINT fk_shoot_location_plan
        FOREIGN KEY (plan_id) REFERENCES planner.plan (plan_id);

ALTER TABLE planner.shoot_schedule_location
    ADD CONSTRAINT fk_shoot_schedule_location_plan
        FOREIGN KEY (plan_id) REFERENCES planner.plan (plan_id);

-- The gear list belongs to one plan and goes with it: deleting the plan
-- deletes its gear rows.
ALTER TABLE planner.plan_gear
    ADD CONSTRAINT fk_plan_gear_plan
        FOREIGN KEY (plan_id) REFERENCES planner.plan (plan_id)
        ON DELETE CASCADE;

-- A shot belongs to one plan and goes with it: deleting the plan deletes its
-- shots, so `planner.delete_plan` needs no statement of its own for them.
ALTER TABLE planner.shot
    ADD CONSTRAINT fk_shot_plan
        FOREIGN KEY (plan_id) REFERENCES planner.plan (plan_id)
        ON DELETE CASCADE;

-- A shot location belongs to one plan and goes with it: deleting the plan
-- deletes its locations, so `planner.delete_plan` needs no statement of its own
-- for them.
ALTER TABLE planner.shot_location
    ADD CONSTRAINT fk_shot_location_plan
        FOREIGN KEY (plan_id) REFERENCES planner.plan (plan_id)
        ON DELETE CASCADE;

-- A shot setup belongs to one plan and goes with it: deleting the plan deletes
-- its setups, so `planner.delete_plan` needs no statement of its own for them.
ALTER TABLE planner.shot_setup
    ADD CONSTRAINT fk_shot_setup_plan
        FOREIGN KEY (plan_id) REFERENCES planner.plan (plan_id)
        ON DELETE CASCADE;

-- A note belongs to one plan and goes with it: deleting the plan deletes all
-- of its notes, so `planner.delete_plan` needs no statement of its own for them.
ALTER TABLE planner.plan_note
    ADD CONSTRAINT fk_plan_note_plan
        FOREIGN KEY (plan_id) REFERENCES planner.plan (plan_id)
        ON DELETE CASCADE;

-- A participant's place on a plan goes with the plan: deleting the plan removes
-- its people from it, but not their contacts, so `planner.delete_plan` needs no
-- statement of its own for them.
ALTER TABLE planner.plan_participant
    ADD CONSTRAINT fk_plan_participant_plan
        FOREIGN KEY (plan_id) REFERENCES planner.plan (plan_id)
        ON DELETE CASCADE;

-- A mood board reference belongs to one plan and goes with it: deleting the
-- plan deletes its references, and through `fk_plan_reference_image_reference`
-- their pictures, so `planner.delete_plan` needs no statement of its own.
ALTER TABLE planner.plan_reference
    ADD CONSTRAINT fk_plan_reference_plan
        FOREIGN KEY (plan_id) REFERENCES planner.plan (plan_id)
        ON DELETE CASCADE;

-- A mood board folder belongs to one plan and goes with it: deleting the plan
-- deletes its folders, so `planner.delete_plan` needs no statement of its own.
ALTER TABLE planner.plan_reference_folder
    ADD CONSTRAINT fk_plan_reference_folder_plan
        FOREIGN KEY (plan_id) REFERENCES planner.plan (plan_id)
        ON DELETE CASCADE;

-- A custom hero picture belongs to one plan and goes with it: deleting the plan
-- deletes its picture, so `planner.delete_plan` needs no statement of its own.
ALTER TABLE planner.plan_custom_image
    ADD CONSTRAINT fk_plan_custom_image_plan
        FOREIGN KEY (plan_id) REFERENCES planner.plan (plan_id)
        ON DELETE CASCADE;

-- A timeline block belongs to one plan and goes with it: deleting the plan
-- deletes its blocks, so `planner.delete_plan` needs no statement of its own
-- for them.
ALTER TABLE planner.timeline_entry
    ADD CONSTRAINT fk_timeline_entry_plan
        FOREIGN KEY (plan_id) REFERENCES planner.plan (plan_id)
        ON DELETE CASCADE;

COMMENT ON COLUMN planner.plan.description_json IS
    'The rich-text editor state of the plan''s description, or null while the plan has none.';

COMMENT ON COLUMN planner.plan.description_text IS
    'The plan''s description as plain text, for Claude to read. An empty string when nothing was written.';

COMMENT ON COLUMN planner.plan.description_revision IS
    'Goes up by one on every description save. A save that names an older revision is refused, so a stale browser tab cannot replace a newer description.';

COMMENT ON COLUMN planner.plan.ripple_shots IS
    'True when moving or resizing a scheduled shot automatically shifts the later shots in its row (location); false (the default) asks first.';
