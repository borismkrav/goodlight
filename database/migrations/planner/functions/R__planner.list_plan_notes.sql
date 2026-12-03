-- `planner.list_plan_notes`: return one plan's notes as rail rows, newest first.
--
-- `PlanNoteService.list_notes` calls this through `DbService.call_sp_many`.
-- A rail row has the title, a short preview of the text, and the two times, but
-- not the editor state, so listing many notes does not send every note's full
-- content. The order is the time the note was created, newest first, and not
-- the time it was last changed: a note that moved to the top each time the
-- person typed in it would jump under the pointer while they write.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.list_plan_notes(uuid);

CREATE FUNCTION planner.list_plan_notes(
    _plan_id uuid
)
RETURNS TABLE (
    plan_note_id  uuid,
    title         text,
    preview_text  text,
    created_at    timestamp with time zone,
    updated_at    timestamp with time zone
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        planner.plan_note.plan_note_id,
        planner.plan_note.title,
        left(planner.plan_note.content_text, 200),
        planner.plan_note.created_at,
        planner.plan_note.updated_at
    FROM planner.plan_note
    WHERE planner.plan_note.plan_id = _plan_id
    ORDER BY planner.plan_note.created_at DESC,
             planner.plan_note.plan_note_id;
$$;
