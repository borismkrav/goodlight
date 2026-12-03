-- `planner.get_agent_archetype`: return the session personality with this id, or no row.
--
-- `AgentArchetypeService` calls this through `DbService.call_sp_one_or_none`
-- before it saves a person's choice and before it writes a preview reply,
-- so an unknown id is reported as "not found" instead of failing on the
-- foreign key or calling Claude with no voice.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- return type.

DROP FUNCTION IF EXISTS planner.get_agent_archetype(varchar);

CREATE FUNCTION planner.get_agent_archetype(_agent_archetype_id varchar)
RETURNS SETOF planner.agent_archetype
LANGUAGE sql
STABLE
AS $$
    SELECT *
    FROM planner.agent_archetype
    WHERE planner.agent_archetype.agent_archetype_id = _agent_archetype_id;
$$;
