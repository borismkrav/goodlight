-- `planner.delete_plan_note`: remove one note from a plan, and return its id.
--
-- `PlanNoteService.delete_note` calls this through
-- `DbService.call_sp_one_or_none`. `_plan_id` is part of the match, so a note
-- id that belongs to another plan deletes nothing and returns no row, which
-- the service reports as "not on this plan". Only the id comes back, because the
-- caller needs to know whether a row was deleted and nothing else; returning the
-- whole note would send back its editor state, which can be hundreds of
-- kilobytes.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.delete_plan_note(uuid, uuid);

CREATE FUNCTION planner.delete_plan_note(
    _plan_id       uuid,
    _plan_note_id  uuid
)
RETURNS TABLE (plan_note_id uuid)
LANGUAGE sql
AS $$
    DELETE FROM planner.plan_note
    WHERE planner.plan_note.plan_id = _plan_id
      AND planner.plan_note.plan_note_id = _plan_note_id
    RETURNING planner.plan_note.plan_note_id;
$$;
