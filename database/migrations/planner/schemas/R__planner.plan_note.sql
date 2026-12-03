-- Constraints for `planner.plan_note`.
--
-- The versioned script creates the columns only. The primary key, the checks,
-- and the index live here. The foreign key to `planner.plan` is in
-- `R__planner.plan.sql`, next to the primary key it depends on.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Each
-- constraint is dropped and added again, so the definitions below are the
-- ones in the database after every run.

DROP INDEX IF EXISTS planner.ix_plan_note_plan_id;
ALTER TABLE planner.plan_note DROP CONSTRAINT IF EXISTS ck_plan_note_content_revision_positive;
ALTER TABLE planner.plan_note DROP CONSTRAINT IF EXISTS ck_plan_note_content_json_size;
ALTER TABLE planner.plan_note DROP CONSTRAINT IF EXISTS ck_plan_note_content_text_length;
ALTER TABLE planner.plan_note DROP CONSTRAINT IF EXISTS ck_plan_note_title_length;
ALTER TABLE planner.plan_note DROP CONSTRAINT IF EXISTS pk_plan_note;

ALTER TABLE planner.plan_note
    ADD CONSTRAINT pk_plan_note PRIMARY KEY (plan_note_id);

-- The caps keep one note from growing without limit. The app enforces the
-- same numbers on `PlanNoteTitleUpdate` and `PlanNoteContentUpdate`, so the
-- screen gets a 422 it can show before the database refuses.
ALTER TABLE planner.plan_note
    ADD CONSTRAINT ck_plan_note_title_length
        CHECK (char_length(title) <= 200);

ALTER TABLE planner.plan_note
    ADD CONSTRAINT ck_plan_note_content_text_length
        CHECK (char_length(content_text) <= 50000);

-- The editor state is much larger than its text, because every formatted run
-- is an object with its own keys, so it has its own cap.
ALTER TABLE planner.plan_note
    ADD CONSTRAINT ck_plan_note_content_json_size
        CHECK (content_json IS NULL OR octet_length(content_json::text) <= 500000);

-- The rail lists one plan's notes, so the plan id is the lookup column.
ALTER TABLE planner.plan_note
    ADD CONSTRAINT ck_plan_note_content_revision_positive
        CHECK (content_revision >= 1);

CREATE INDEX ix_plan_note_plan_id ON planner.plan_note (plan_id);

COMMENT ON TABLE planner.plan_note IS
    'One note the person keeps on a plan: a title, the rich-text editor state, and the same content as plain text. A plan has any number of notes.';
