-- `planner.get_plan_note`: return one note of a plan, or no row.
--
-- `PlanNoteService.get_note` calls this through `DbService.call_sp_one_or_none`.
-- `_plan_id` is part of the match, so a note id that belongs to another plan
-- returns no row, which the service reports as "not on this plan".
--
-- Argument names start with `_` so a name such as `_plan_id` is the
-- argument and `plan_id` is the column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.get_plan_note(uuid, uuid);

CREATE FUNCTION planner.get_plan_note(
    _plan_id       uuid,
    _plan_note_id  uuid
)
RETURNS SETOF planner.plan_note
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.plan_note
    WHERE planner.plan_note.plan_id = _plan_id
      AND planner.plan_note.plan_note_id = _plan_note_id;
$$;
