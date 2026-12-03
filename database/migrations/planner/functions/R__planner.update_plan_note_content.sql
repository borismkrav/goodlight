-- `planner.update_plan_note_content`: replace the content of one note of a plan, and return it.
--
-- `PlanNoteService.save_note_content` calls this through
-- `DbService.call_sp_one_or_none` every time the editor autosaves. The editor
-- state and its plain text are replaced together, so the preview in the rail
-- and the text Claude reads never describe different content. `_plan_id` is
-- part of the match, so a note id that belongs to another plan changes nothing
-- and returns no row. `updated_at` moves to now and `content_revision` goes up
-- by one.
--
-- `_base_content_revision` is the revision the editor's text started from. The
-- row is changed only while it still has that revision. When another browser
-- tab saved first, the revision has moved on, nothing is written, and no row
-- comes back; the Python side then reads the note to tell a missing note
-- (404) from a note that changed elsewhere (409), so the person's newer save in
-- the other tab is never silently replaced.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.update_plan_note_content(uuid, uuid, jsonb, text);
DROP FUNCTION IF EXISTS planner.update_plan_note_content(uuid, uuid, integer, jsonb, text);

CREATE FUNCTION planner.update_plan_note_content(
    _plan_id                uuid,
    _plan_note_id           uuid,
    _base_content_revision  integer,
    _content_json           jsonb,
    _content_text           text
)
RETURNS SETOF planner.plan_note
LANGUAGE sql
AS $$
    UPDATE planner.plan_note
    SET content_json = _content_json,
        content_text = _content_text,
        content_revision = planner.plan_note.content_revision + 1,
        updated_at = now()
    WHERE planner.plan_note.plan_id = _plan_id
      AND planner.plan_note.plan_note_id = _plan_note_id
      AND planner.plan_note.content_revision = _base_content_revision
    RETURNING *;
$$;
