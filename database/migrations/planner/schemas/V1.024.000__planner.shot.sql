-- Create `planner.shot`, one row per shot on a plan's shot list.
--
-- A shot is a picture the photographer wants to come home with, such as
-- "skyline from the pier, wide lens". Claude can suggest shots from the
-- subject, the approved location, and the light, and the person accepts,
-- edits, drags them into order, and marks them captured on the shoot day.
-- `ShotService` is the only code that writes this table.
--
-- `shot_id` is the shot's permanent identity. The number the screen shows
-- ("01", "02") and the letter of its setup ("A", "B") are worked out from the
-- order of the rows every time the list is drawn and are never stored, so
-- moving a shot changes how it is numbered and never changes its id.
--
-- `shot_setup_id` is the setup the shot is shot in (see `planner.shot_setup`),
-- or null while the shot is not in a setup yet. A setup is optional: a simple
-- shoot has none and every shot is unassigned.
--
-- `sequence` is the shot's place inside its setup (or inside the unassigned
-- shots), counted from 1. A drag renumbers every shot it touches in one
-- statement, so there is no uniqueness rule on it: a removed shot keeps its old
-- number, and a gap or a repeat is harmless because the screen only reads the
-- order.
--
-- `shot_type` is the framing preset, one of `establishing`, `wide`,
-- `full_length`, `medium`, `close_up`, or `detail`. Null means not chosen.
--
-- `capture_status` is the shoot-day progress of the shot: `planned`,
-- `captured`, or `skipped`. It is separate from `shot_status`,
-- which only records whether the person has reviewed Claude's suggestion.
--
-- `reference_image_updated_at` is when the shot's reference picture was last
-- stored, or null when the shot has none. The picture bytes are in
-- `planner.shot_reference_image`. The time also goes into the picture's
-- address, so the browser fetches the new bytes after a replacement.
--
-- A shot holds creative data only and has no scheduled time or length. When a
-- shot is placed on the shoot day, the start and end live in a
-- `planner.timeline_entry` row that points at the shot, so a shot stays valid
-- when it is not scheduled. How long a shot takes is decided on the timeline
-- only: a new shot block is 5 minutes long and the person resizes it there.
--
-- `pose` and `lighting` are optional notes on how the subject stands and how
-- the shot is lit. They show in the expanded shot card.
--
-- `captured_at` is the moment the person marked the shot `captured`, or null
-- while it is not captured. It records what happened and is kept apart from the
-- planned times in `planner.timeline_entry`, so marking a shot captured never
-- overwrites its plan.
--
-- The kit items planned for the shot are not a column here. A shot may need
-- several, so they are rows of `planner.shot_plan_gear`, and the view
-- `planner.shots` adds them to each shot as `plan_gear_ids`.
--
-- `shot_status` is `suggested` (Claude proposed it and the person has not
-- answered), `accepted` (it is on the shot list), or `removed` (the person
-- dropped it). A removed row stays stored so Claude does not suggest the same
-- shot again. The primary key and the checks are in `R__planner.shot.sql`. The
-- foreign key to `planner.plan` is in `R__planner.plan.sql` and the one to
-- `planner.shot_setup` is in `R__planner.shot_setup.sql`, next to the keys
-- they depend on.

CREATE TABLE IF NOT EXISTS planner.shot (
    shot_id                     UUID                     NOT NULL DEFAULT gen_random_uuid(),
    plan_id                     UUID                     NOT NULL,
    shot_setup_id               UUID                     NULL,
    sequence                    INTEGER                  NOT NULL,
    title                       TEXT                     NOT NULL,
    description                 TEXT                     NULL,
    shot_type                   VARCHAR(16)              NULL,
    pose                        TEXT                     NULL,
    lighting                    TEXT                     NULL,
    capture_status              VARCHAR(16)              NOT NULL DEFAULT 'planned',
    captured_at                 TIMESTAMP WITH TIME ZONE NULL,
    shot_status                 VARCHAR(16)              NOT NULL DEFAULT 'suggested',
    reference_image_updated_at  TIMESTAMP WITH TIME ZONE NULL,
    created_at                  TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
