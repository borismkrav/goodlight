-- Constraints for `planner.message`.
--
-- The versioned script creates the columns only. The primary key, the checks,
-- and the index live here so they can change by editing this file. The foreign
-- key to `planner.session` is in `R__planner.session.sql`, next to the primary key it
-- depends on, so this file depends on nothing outside this table.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. Each
-- constraint is dropped and added again, so the definitions below are the
-- ones in the database after every run.
--
-- A turn that is not an API call stores null token counts and a null
-- `agent_model_id`. A user turn is that case. An assistant sentence the
-- application writes, such as the line above the location cards, is that
-- case too: Claude did not produce it, so there is nothing to price.
-- An assistant turn from Claude is one API call, so the four counts (input,
-- output, cache creation, cache read) are present and cannot be negative, and
-- `agent_model_id` is the model that call used.
-- The nine columns (the four counts, the model id, and the four prices
-- `planner.insert_message` copied from `planner.agent_model_price`) are stored
-- together: all null, or all set. A row with tokens and no prices, or a model
-- id and no tokens, is rejected, because `cost_usd` is calculated from the
-- counts and the prices of the same row, and a null price would leave a paid
-- call out of the session total. A `CHECK` accepts a null comparison
-- (`NULL >= 0`), so each column also has an explicit `IS NOT NULL`. Summing the token columns for a session
-- counts each API call once.

DROP INDEX IF EXISTS planner.ix_message_session_id;
ALTER TABLE planner.message DROP CONSTRAINT IF EXISTS ck_message_api_call;
ALTER TABLE planner.message DROP CONSTRAINT IF EXISTS ck_message_role;
ALTER TABLE planner.message DROP CONSTRAINT IF EXISTS pk_message;

ALTER TABLE planner.message
    ADD CONSTRAINT pk_message PRIMARY KEY (message_id);

ALTER TABLE planner.message
    ADD CONSTRAINT ck_message_role
        CHECK (message_role IN ('user', 'assistant'));

ALTER TABLE planner.message
    ADD CONSTRAINT ck_message_api_call
        CHECK (
            (
                input_tokens IS NULL
                AND output_tokens IS NULL
                AND cache_creation_input_tokens IS NULL
                AND cache_read_input_tokens IS NULL
                AND agent_model_id IS NULL
                AND input_usd_per_million IS NULL
                AND output_usd_per_million IS NULL
                AND cache_write_usd_per_million IS NULL
                AND cache_read_usd_per_million IS NULL
            )
            OR (
                message_role = 'assistant'
                AND input_tokens IS NOT NULL
                AND output_tokens IS NOT NULL
                AND cache_creation_input_tokens IS NOT NULL
                AND cache_read_input_tokens IS NOT NULL
                AND input_tokens >= 0
                AND output_tokens >= 0
                AND cache_creation_input_tokens >= 0
                AND cache_read_input_tokens >= 0
                AND agent_model_id IS NOT NULL
                AND length(agent_model_id) > 0
                AND input_usd_per_million IS NOT NULL
                AND output_usd_per_million IS NOT NULL
                AND cache_write_usd_per_million IS NOT NULL
                AND cache_read_usd_per_million IS NOT NULL
                AND input_usd_per_million >= 0
                AND output_usd_per_million >= 0
                AND cache_write_usd_per_million >= 0
                AND cache_read_usd_per_million >= 0
            )
        );

-- A session is read in the order the turns were stored.
CREATE INDEX ix_message_session_id
    ON planner.message (session_id, message_id);

COMMENT ON TABLE planner.message IS
    'One turn of a session, with the token counts when Claude produced it.';

COMMENT ON COLUMN planner.message.is_visible_to_user IS
    'False for a turn the application wrote to steer Claude; the session screen omits it.';
