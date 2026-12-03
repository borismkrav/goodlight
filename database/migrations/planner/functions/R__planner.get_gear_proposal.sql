-- `planner.get_gear_proposal`: return one gear card of one session, or no row.
--
-- `GearService` calls this before a card button changes anything. The row
-- comes back only when the card belongs to `_session_id`, so a button in one
-- session cannot act on a card of another session by passing its id. The caller
-- has already checked that the session belongs to the person.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

DROP FUNCTION IF EXISTS planner.get_gear_proposal(uuid, uuid);

CREATE FUNCTION planner.get_gear_proposal(
    _session_id           uuid,
    _gear_proposal_id  uuid
)
RETURNS SETOF planner.gear_proposal
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.gear_proposal
    WHERE planner.gear_proposal.session_id = _session_id
      AND planner.gear_proposal.gear_proposal_id = _gear_proposal_id;
$$;
