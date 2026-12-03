-- `planner.update_person_agent`: store the session personality a person picked and the name they gave the assistant, and return the person.
--
-- `AgentArchetypeService.update_person_agent` calls this through
-- `DbService.call_sp_one_or_none` when Save is pressed on the Agent settings
-- page. Only `agent_archetype_id` and `agent_name` change. Both are saved in
-- one statement because the page saves them together: picking a card sets
-- the draft name to that card's name, so saving one without the other would
-- store a name that belongs to a different personality. `updated_at` stays
-- as it was, because it is the "Last updated" time of the profile fields on
-- the personal settings page, and the agent settings do not change those.
-- Zero rows come back when the person id is unknown, which the Python side
-- reports as `PersonNotFound`. The service checks the personality id first,
-- so the foreign key on the column is a second guard, not the usual path.
--
-- The saved row is read back from the view `planner.persons`, so this
-- function returns the same columns as `planner.get_person`, and the page can
-- put the returned person in place of the old one. This function is
-- `plpgsql` so the read runs after the update and sees it.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS planner.update_person_agent(uuid, varchar, text);

CREATE FUNCTION planner.update_person_agent(
    _person_id          uuid,
    _agent_archetype_id varchar,
    _agent_name         text
)
RETURNS SETOF planner.persons
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE planner.person
    SET agent_archetype_id = _agent_archetype_id,
        agent_name = _agent_name
    WHERE planner.person.person_id = _person_id;

    RETURN QUERY
        SELECT *
        FROM planner.persons
        WHERE planner.persons.person_id = _person_id;
END;
$$;
