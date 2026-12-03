-- Constraints for `planner.shot`.
--
-- The versioned script creates the columns only. The primary key, the
-- checks, and the index live here. The foreign key to `planner.plan` is in
-- `R__planner.plan.sql` and the one to `planner.shot_setup` is in
-- `R__planner.shot_setup.sql`, next to the primary keys they depend on.
--
-- `fk_timeline_entry_shot`, `fk_shot_reference_image_shot`, and
-- `fk_shot_plan_gear_shot` point at `pk_shot`, and dropping a primary key
-- removes every foreign key that references it. Keeping those foreign keys in
-- this file means one run drops and re-creates them with the primary key. If
-- one lived in another repeatable file, an edit here would remove it and
-- Flyway would not re-run that other file.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Each
-- constraint is dropped and added again, so the definitions below are the
-- ones in the database after every run.

ALTER TABLE planner.shot_plan_gear DROP CONSTRAINT IF EXISTS fk_shot_plan_gear_shot;
ALTER TABLE planner.shot_reference_image DROP CONSTRAINT IF EXISTS fk_shot_reference_image_shot;
ALTER TABLE planner.timeline_entry DROP CONSTRAINT IF EXISTS fk_timeline_entry_shot;
DROP INDEX IF EXISTS planner.ix_shot_plan_id_shot_setup_id_sequence;
DROP INDEX IF EXISTS planner.ix_shot_plan_id_sequence;
ALTER TABLE planner.shot DROP CONSTRAINT IF EXISTS ck_shot_title_not_blank;
ALTER TABLE planner.shot DROP CONSTRAINT IF EXISTS ck_shot_sequence_positive;
ALTER TABLE planner.shot DROP CONSTRAINT IF EXISTS ck_shot_status;
ALTER TABLE planner.shot DROP CONSTRAINT IF EXISTS ck_shot_capture_status;
ALTER TABLE planner.shot DROP CONSTRAINT IF EXISTS ck_shot_shot_type;
ALTER TABLE planner.shot DROP CONSTRAINT IF EXISTS ck_shot_lighting_not_blank;
ALTER TABLE planner.shot DROP CONSTRAINT IF EXISTS ck_shot_pose_not_blank;
ALTER TABLE planner.shot DROP CONSTRAINT IF EXISTS pk_shot;

ALTER TABLE planner.shot
    ADD CONSTRAINT pk_shot PRIMARY KEY (shot_id);

-- A shot's reference picture belongs to the shot and goes with it: deleting
-- the shot deletes the picture row.
ALTER TABLE planner.shot_reference_image
    ADD CONSTRAINT fk_shot_reference_image_shot
        FOREIGN KEY (shot_id) REFERENCES planner.shot (shot_id)
        ON DELETE CASCADE;

-- A shot's planned kit items belong to the shot and go with it: deleting the
-- shot deletes its rows in `planner.shot_plan_gear`.
ALTER TABLE planner.shot_plan_gear
    ADD CONSTRAINT fk_shot_plan_gear_shot
        FOREIGN KEY (shot_id) REFERENCES planner.shot (shot_id)
        ON DELETE CASCADE;

-- A timeline block of kind `shot` is the shot's place on the shoot day, so it
-- goes with the shot if the row is ever deleted. A shot is normally only marked
-- `removed`, and `planner.set_shot_status` removes its blocks then; this rule is
-- the safety net for a real delete.
ALTER TABLE planner.timeline_entry
    ADD CONSTRAINT fk_timeline_entry_shot
        FOREIGN KEY (shot_id) REFERENCES planner.shot (shot_id)
        ON DELETE CASCADE;

-- Null (no note) is allowed. An empty string is not, so "no note" has one
-- spelling.
ALTER TABLE planner.shot
    ADD CONSTRAINT ck_shot_pose_not_blank
        CHECK (btrim(pose) <> '');

ALTER TABLE planner.shot
    ADD CONSTRAINT ck_shot_lighting_not_blank
        CHECK (btrim(lighting) <> '');

ALTER TABLE planner.shot
    ADD CONSTRAINT ck_shot_status
        CHECK (shot_status IN ('suggested', 'accepted', 'removed'));

-- The shoot-day progress of a shot. It is a separate column from
-- `shot_status`: one answers "did the person review Claude's suggestion", the
-- other answers "has the picture been taken".
ALTER TABLE planner.shot
    ADD CONSTRAINT ck_shot_capture_status
        CHECK (capture_status IN ('planned', 'captured', 'skipped'));

-- Null (not chosen) is allowed: a check passes when its value is null.
ALTER TABLE planner.shot
    ADD CONSTRAINT ck_shot_shot_type
        CHECK (shot_type IN (
            'establishing',
            'wide',
            'full_length',
            'medium',
            'close_up',
            'detail'
        ));

ALTER TABLE planner.shot
    ADD CONSTRAINT ck_shot_sequence_positive
        CHECK (sequence >= 1);

ALTER TABLE planner.shot
    ADD CONSTRAINT ck_shot_title_not_blank
        CHECK (btrim(title) <> '');

CREATE INDEX ix_shot_plan_id_shot_setup_id_sequence
    ON planner.shot (plan_id, shot_setup_id, sequence);

COMMENT ON TABLE planner.shot IS
    'The shot list of a plan: one row per shot, with its setup, shot type, pose and lighting notes, a shoot-day capture status and capture time, a reference picture time, and a review status of suggested, accepted, or removed. Scheduled times are in planner.timeline_entry.';
