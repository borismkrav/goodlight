-- Create `planner.plan_note`, one note the person keeps on a plan.
--
-- A plan has any number of notes, and they can be written at any time, before
-- or after the shoot. The Notes tab lists them in a rail on the left and opens
-- one in a rich-text editor. `title` is the name shown in the rail; an empty
-- string means the person has not named it, and the screen shows "Untitled
-- note". `content_json` is the editor's own saved state (a Lexical editor
-- state), stored as JSONB so the formatting comes back exactly as it was typed;
-- it is null for a note nobody has typed in yet. `content_text` is the same
-- content as plain text, kept next to it so the rail can show a preview and
-- Claude can read a note without understanding the editor's format. An empty
-- string means nothing was written. `created_at` fixes the note's place in the
-- rail, and `updated_at` is when the title or the content last changed.
-- `content_revision` goes up by one on every content save. The editor sends the
-- revision its text started from, and `planner.update_plan_note_content` refuses
-- the save when the note has moved on, so a second browser tab with an old copy
-- cannot silently replace newer words. A rename does not change it, because a
-- new title does not make the editor's words out of date. The
-- primary key, the checks, and the index are in `R__planner.plan_note.sql`; the
-- foreign key to `planner.plan` is in `R__planner.plan.sql`, next to the
-- primary key it depends on.

CREATE TABLE IF NOT EXISTS planner.plan_note (
    plan_note_id  UUID                     NOT NULL DEFAULT gen_random_uuid(),
    plan_id       UUID                     NOT NULL,
    title         TEXT                     NOT NULL DEFAULT '',
    content_json  JSONB                    NULL,
    content_text  TEXT                     NOT NULL DEFAULT '',
    content_revision INTEGER               NOT NULL DEFAULT 1,
    created_at    TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
    updated_at    TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
