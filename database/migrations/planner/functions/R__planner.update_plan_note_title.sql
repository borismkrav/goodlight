-- `planner.update_plan_note_title`: rename one note of a plan, and return it.
--
-- `PlanNoteService.rename_note` calls this through
-- `DbService.call_sp_one_or_none`. `_plan_id` is part of the match, so a note
-- id that belongs to another plan changes nothing and returns no row, which
-- the service reports as "not on this plan". `updated_at` moves to now.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.update_plan_note_title(uuid, uuid, text);

CREATE FUNCTION planner.update_plan_note_title(
    _plan_id       uuid,
    _plan_note_id  uuid,
    _title         text
)
RETURNS SETOF planner.plan_note
LANGUAGE sql
AS $$
    UPDATE planner.plan_note
    SET title = _title,
        updated_at = now()
    WHERE planner.plan_note.plan_id = _plan_id
      AND planner.plan_note.plan_note_id = _plan_note_id
    RETURNING *;
$$;
