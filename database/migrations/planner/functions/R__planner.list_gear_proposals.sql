-- `planner.list_gear_proposals`: return every gear card of one session, oldest
-- first.
--
-- `GearService.list_gear_proposals` calls this when a session is read, so the
-- session screen can draw each card from the row its session message points at.
-- The card's state is read from the row, not from the message, because it
-- changes after the message is stored and a stored message is not edited.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.list_gear_proposals(uuid);

CREATE FUNCTION planner.list_gear_proposals(
    _session_id uuid
)
RETURNS SETOF planner.gear_proposal
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.gear_proposal
    WHERE planner.gear_proposal.session_id = _session_id
    ORDER BY planner.gear_proposal.created_at,
             planner.gear_proposal.gear_proposal_id;
$$;
