-- `planner.insert_plan_note`: add an empty note to a plan, and return it.
--
-- `PlanNoteService.create_note` calls this through `DbService.call_sp_one`
-- when the person presses New on the Notes tab. The note starts with no title
-- and no content, so it is a row of column defaults; the person names it and
-- types in it afterwards.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.insert_plan_note(uuid);

CREATE FUNCTION planner.insert_plan_note(
    _plan_id uuid
)
RETURNS SETOF planner.plan_note
LANGUAGE sql
AS $$
    INSERT INTO planner.plan_note (plan_id)
    VALUES (_plan_id)
    RETURNING *;
$$;
