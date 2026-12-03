-- Create `planner.agent_archetype`, one row per personality the session assistant can speak in.
--
-- The Agent settings page lists these rows as cards, and each person picks
-- one (`planner.person.agent_archetype_id`). `agent_archetype_id` is a short
-- readable key such as `production_assistant`, because the person column's
-- default names a row by it. `agent_archetype_name`, `tagline`,
-- `description`, `traits`, `sample_quote`, and `avatar_path` are what the
-- card shows; `avatar_path` is the path of the image file the frontend
-- serves. `voice_prompt` is the instruction Claude gets in every session reply
-- of a person who picked this row, so changing it changes how the assistant
-- talks. `sort_order` is the position of the card on the page.
--
-- The primary key, the check on `sort_order`, and the foreign key from
-- `planner.person` are in `R__planner.agent_archetype.sql`. The rows are in
-- `R__planner.agent_archetype_seed.sql`.

CREATE TABLE IF NOT EXISTS planner.agent_archetype (
    agent_archetype_id   VARCHAR(32)              NOT NULL,
    agent_archetype_name TEXT                     NOT NULL,
    tagline              TEXT                     NOT NULL,
    description          TEXT                     NOT NULL,
    traits               TEXT[]                   NOT NULL DEFAULT '{}',
    sample_quote         TEXT                     NOT NULL,
    avatar_path          TEXT                     NOT NULL,
    voice_prompt         TEXT                     NOT NULL,
    sort_order           INTEGER                  NOT NULL,
    created_at           TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
