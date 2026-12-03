-- Constraints for `planner.agent_model_price`.
--
-- The versioned script creates the columns only. The primary key and the
-- check live here. No other table has a foreign key to this one:
-- `planner.message` copies the rates it was priced at and does not point back
-- at the price row.
--
-- This script runs before `R__planner.agent_model_price_seed.sql`, because
-- Flyway runs repeatable scripts in the order of their descriptions, and the
-- seed needs the primary key for its `ON CONFLICT`.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script.

ALTER TABLE planner.agent_model_price DROP CONSTRAINT IF EXISTS ck_agent_model_price_rates_not_negative;
ALTER TABLE planner.agent_model_price DROP CONSTRAINT IF EXISTS ck_agent_model_price_prompt_token_count_above;
ALTER TABLE planner.agent_model_price DROP CONSTRAINT IF EXISTS pk_agent_model_price;

-- One price per model, start time, and prompt-length tier.
-- `planner.insert_message` finds the price in force with
-- `ORDER BY effective_from DESC, prompt_token_count_above DESC`, so two rows
-- with the same start time and tier would make that choice ambiguous.
ALTER TABLE planner.agent_model_price
    ADD CONSTRAINT pk_agent_model_price
        PRIMARY KEY (agent_model_id, effective_from, prompt_token_count_above);

ALTER TABLE planner.agent_model_price
    ADD CONSTRAINT ck_agent_model_price_prompt_token_count_above
        CHECK (prompt_token_count_above >= 0);

ALTER TABLE planner.agent_model_price
    ADD CONSTRAINT ck_agent_model_price_rates_not_negative
        CHECK (
            input_usd_per_million >= 0
            AND output_usd_per_million >= 0
            AND cache_write_usd_per_million >= 0
            AND cache_read_usd_per_million >= 0
        );

COMMENT ON TABLE planner.agent_model_price IS
    'Bedrock price per million tokens for one model from one start time; a price change is a new row.';
