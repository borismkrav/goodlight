-- `planner.list_agent_archetype`: return every session personality in the order the page shows them.
--
-- `AgentArchetypeService.list_agent_archetypes` calls this through
-- `DbService.call_sp_many` for the cards on the Agent settings page.
-- `agent_archetype_id` breaks a tie between two rows with the same
-- `sort_order`, so the order is the same on every call.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- return type.

DROP FUNCTION IF EXISTS planner.list_agent_archetype();

CREATE FUNCTION planner.list_agent_archetype()
RETURNS SETOF planner.agent_archetype
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.agent_archetype
    ORDER BY planner.agent_archetype.sort_order, planner.agent_archetype.agent_archetype_id;
$$;
