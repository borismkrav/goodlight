-- Create the view `planner.persons`.
--
-- One row per `planner.person` row: every column of the table, plus
-- `photo_updated_at`, the `updated_at` of the person's row in
-- `planner.person_photo`, or null when the person has no photo. The
-- application turns that time into the avatar's photo URL, so it can show
-- the photo, or the initials when there is none, without a second request.
-- The view carries only the time and never `image_bytes`, so reading a
-- person stays small; the bytes are read by `planner.get_person_photo`.
--
-- It also carries `agent_archetype_avatar_path`, the `avatar_path` of the
-- person's row in `planner.agent_archetype`, so every session can show the
-- avatar of the personality the person picked next to each assistant reply,
-- from the person the browser already holds. Without it the session would need
-- a second request for the personality list. The name shown next to the
-- avatar is the person's own `agent_name` column. The join is an inner join
-- because `planner.person.agent_archetype_id` is never null and its foreign
-- key always points at a row. `voice_prompt` is left out:
-- it is for Claude, and the browser never needs it.
--
-- Every stored function that returns a person to the application reads it
-- from this view, so a new person field reaches all of them by being added
-- here.
--
-- This is a repeatable script, so it is edited in place. Its name starts with
-- `0_` so Flyway runs it before the stored functions that return its row
-- type: repeatable scripts run in alphabetical order, and `0` sorts before
-- every letter.

CREATE OR REPLACE VIEW planner.persons AS
SELECT
    planner.person.person_id,
    planner.person.first_name,
    planner.person.last_name,
    planner.person.preferred_name,
    planner.person.locality,
    planner.person.administrative_area_level_1,
    planner.person.country,
    planner.person.genres,
    planner.person.level,
    planner.person.agent_archetype_id,
    planner.person.agent_name,
    planner.person.theme_preference,
    planner.person.font_preference,
    planner.person.temperature_unit,
    planner.person.distance_unit,
    planner.person.theme_primary_color,
    planner.person.theme_secondary_color,
    planner.person.theme_tertiary_color,
    planner.person.theme_neutral_color,
    planner.person.created_at,
    planner.person.updated_at,
    planner.person_photo.updated_at AS photo_updated_at,
    planner.agent_archetype.avatar_path AS agent_archetype_avatar_path
FROM planner.person
LEFT JOIN planner.person_photo
    ON planner.person_photo.person_id = planner.person.person_id
JOIN planner.agent_archetype
    ON planner.agent_archetype.agent_archetype_id = planner.person.agent_archetype_id;
