-- Constraints for `planner.timeline_entry`.
--
-- The versioned script creates the columns only. The primary key, the
-- checks, and the index live here. The foreign key to `planner.plan` is in
-- `R__planner.plan.sql`, the one to `planner.shot` is in `R__planner.shot.sql`,
-- and the one to `planner.shot_setup` is in `R__planner.shot_setup.sql`, next to
-- the primary keys they depend on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Each
-- constraint is dropped and added again, so the definitions below are the
-- ones in the database after every run.

DROP INDEX IF EXISTS planner.uq_timeline_entry_active_shot_setup;
DROP INDEX IF EXISTS planner.uq_timeline_entry_active_shot;
DROP INDEX IF EXISTS planner.ix_timeline_entry_plan_id_start;
ALTER TABLE planner.timeline_entry DROP CONSTRAINT IF EXISTS ck_timeline_entry_kind_matches_references;
ALTER TABLE planner.timeline_entry DROP CONSTRAINT IF EXISTS ck_timeline_entry_title_not_blank;
ALTER TABLE planner.timeline_entry DROP CONSTRAINT IF EXISTS ck_timeline_entry_ends_after_start;
ALTER TABLE planner.timeline_entry DROP CONSTRAINT IF EXISTS ck_timeline_entry_within_two_days;
ALTER TABLE planner.timeline_entry DROP CONSTRAINT IF EXISTS ck_timeline_entry_status;
ALTER TABLE planner.timeline_entry DROP CONSTRAINT IF EXISTS ck_timeline_entry_kind;
ALTER TABLE planner.timeline_entry DROP CONSTRAINT IF EXISTS pk_timeline_entry;

ALTER TABLE planner.timeline_entry
    ADD CONSTRAINT pk_timeline_entry PRIMARY KEY (timeline_entry_id);

-- Postgres rejects any other word.
ALTER TABLE planner.timeline_entry
    ADD CONSTRAINT ck_timeline_entry_kind
        CHECK (entry_kind IN (
            'shot',
            'shot_setup',
            'arrive',
            'lighting_setup',
            'travel',
            'break',
            'packup',
            'other'
        ));

ALTER TABLE planner.timeline_entry
    ADD CONSTRAINT ck_timeline_entry_status
        CHECK (timeline_status IN ('suggested', 'accepted', 'removed'));

-- The schedule starts at midnight on the shoot date and may run into the next
-- day, so a block starts at minute 0 or later and ends by minute 2880 (the
-- midnight that ends the next day).
ALTER TABLE planner.timeline_entry
    ADD CONSTRAINT ck_timeline_entry_within_two_days
        CHECK (start_minute_of_shoot_day >= 0 AND end_minute_of_shoot_day <= 2880);

-- A block ends after it starts. A block that ends exactly where another starts
-- is fine, and two blocks may overlap because overlap can be intentional.
ALTER TABLE planner.timeline_entry
    ADD CONSTRAINT ck_timeline_entry_ends_after_start
        CHECK (end_minute_of_shoot_day > start_minute_of_shoot_day);

-- Null (no title) is allowed for a shot or setup block, which shows the name of
-- what it points at. An empty string is not.
ALTER TABLE planner.timeline_entry
    ADD CONSTRAINT ck_timeline_entry_title_not_blank
        CHECK (btrim(title) <> '');

-- A `shot` block points at a shot and nothing else, a `shot_setup` block points
-- at a setup and nothing else, and an activity points at neither and has a title.
ALTER TABLE planner.timeline_entry
    ADD CONSTRAINT ck_timeline_entry_kind_matches_references
        CHECK (
            (entry_kind = 'shot'
                AND shot_id IS NOT NULL AND shot_setup_id IS NULL)
            OR (entry_kind = 'shot_setup'
                AND shot_setup_id IS NOT NULL AND shot_id IS NULL)
            OR (entry_kind NOT IN ('shot', 'shot_setup')
                AND shot_id IS NULL AND shot_setup_id IS NULL AND title IS NOT NULL)
        );

CREATE INDEX ix_timeline_entry_plan_id_start
    ON planner.timeline_entry (plan_id, start_minute_of_shoot_day);

-- A shot has at most one block on the schedule, and so does a setup. A removed
-- block does not count, so a shot that was unscheduled can be scheduled again.
-- Without these rules two tabs could place the same shot twice, and the Shot
-- List would not know which time to show next to it.
CREATE UNIQUE INDEX uq_timeline_entry_active_shot
    ON planner.timeline_entry (shot_id)
    WHERE shot_id IS NOT NULL AND timeline_status <> 'removed';

CREATE UNIQUE INDEX uq_timeline_entry_active_shot_setup
    ON planner.timeline_entry (shot_setup_id)
    WHERE shot_setup_id IS NOT NULL AND timeline_status <> 'removed';

COMMENT ON TABLE planner.timeline_entry IS
    'The schedule of a plan''s shoot day: one row per block (a shot, a whole shot setup, or a production activity), with start and end minutes counted from midnight on the shoot date, an optional lock, and a status of suggested, accepted, or removed.';
