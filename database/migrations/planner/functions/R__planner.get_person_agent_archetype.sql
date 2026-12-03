-- `planner.get_person_agent_archetype`: return the session personality a person picked and the name they gave the assistant, or no row.
--
-- `AgentArchetypeService.get_person_agent_archetype` calls this through
-- `DbService.call_sp_one_or_none` each time Claude writes a reply the person
-- reads, so the system prompt carries that person's `voice_prompt` and
-- `agent_name`. The person and the personality are read in one statement,
-- so a reply costs one extra query, not two. No row means the person id is
-- unknown, because `planner.person.agent_archetype_id` is never null and its
-- foreign key always points at a row.
--
-- The result is every personality column the Python model reads, plus the
-- person's `agent_name`. That is not the row type of any table, so the
-- columns are listed in `RETURNS TABLE`.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- return type.

DROP FUNCTION IF EXISTS planner.get_person_agent_archetype(uuid);

CREATE FUNCTION planner.get_person_agent_archetype(_person_id uuid)
RETURNS TABLE (
    agent_archetype_id   varchar,
    agent_archetype_name text,
    tagline              text,
    description          text,
    traits               text[],
    sample_quote         text,
    avatar_path          text,
    voice_prompt         text,
    sort_order           integer,
    agent_name           text
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        planner.agent_archetype.agent_archetype_id,
        planner.agent_archetype.agent_archetype_name,
        planner.agent_archetype.tagline,
        planner.agent_archetype.description,
        planner.agent_archetype.traits,
        planner.agent_archetype.sample_quote,
        planner.agent_archetype.avatar_path,
        planner.agent_archetype.voice_prompt,
        planner.agent_archetype.sort_order,
        planner.person.agent_name
    FROM planner.person
    JOIN planner.agent_archetype
        ON planner.agent_archetype.agent_archetype_id = planner.person.agent_archetype_id
    WHERE planner.person.person_id = _person_id;
$$;
