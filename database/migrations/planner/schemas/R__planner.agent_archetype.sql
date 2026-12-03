-- Constraints for `planner.agent_archetype`.
--
-- The versioned script creates the columns only. The primary key and the
-- check live here, together with `fk_person_agent_archetype`, the foreign key
-- from `planner.person` that points at this table. Dropping
-- `pk_agent_archetype` removes that key, so it is dropped and added again in
-- this file.
--
-- This script runs before `R__planner.agent_archetype_seed.sql`, because
-- Flyway runs repeatable scripts in the order of their descriptions, and the
-- seed needs the primary key for its `ON CONFLICT`.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

ALTER TABLE planner.person DROP CONSTRAINT IF EXISTS fk_person_agent_archetype;
ALTER TABLE planner.agent_archetype DROP CONSTRAINT IF EXISTS ck_agent_archetype_sort_order_positive;
ALTER TABLE planner.agent_archetype DROP CONSTRAINT IF EXISTS pk_agent_archetype;

ALTER TABLE planner.agent_archetype
    ADD CONSTRAINT pk_agent_archetype PRIMARY KEY (agent_archetype_id);

ALTER TABLE planner.agent_archetype
    ADD CONSTRAINT ck_agent_archetype_sort_order_positive CHECK (sort_order >= 1);

-- A person can only pick a personality that exists, so a typo in the
-- column default or in a request fails here instead of leaving the session
-- without a voice.
ALTER TABLE planner.person
    ADD CONSTRAINT fk_person_agent_archetype
        FOREIGN KEY (agent_archetype_id)
        REFERENCES planner.agent_archetype (agent_archetype_id);

COMMENT ON TABLE planner.agent_archetype IS
    'One row per personality the session assistant can speak in.';
