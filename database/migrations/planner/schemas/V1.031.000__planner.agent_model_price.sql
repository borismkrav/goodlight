-- Create `planner.agent_model_price`, what one Claude model cost per million tokens from a given time on.
--
-- A price change is a new row with a later `effective_from`, never an edit of
-- an old row. `planner.insert_message` picks the row in force for each Claude
-- call and copies its four rates onto the new `planner.message` row, which is
-- what keeps a session's old cost from changing when a price changes later.
--
-- `agent_model_id` is the Bedrock model id sent on the call. One model has one
-- row per inference-profile prefix (`global.`, `us.`, `eu.`, `jp.`), because
-- the id on the message row is the id that was sent and the prefixes are
-- priced differently. Each rate is in US dollars per 1,000,000 tokens.
-- `cache_write_usd_per_million` is the price of a token written to the prompt
-- cache and `cache_read_usd_per_million` is the price of a token read from it.
-- They are stored as dollar amounts and not as multiples of the input price,
-- because Bedrock changes them on their own (the Claude Sonnet 5.5 cache read
-- price was halved on 2026-10-07 while its input price stayed the same).
--
-- Some models price a call by the length of its prompt. `prompt_token_count_above`
-- is the tier's lower bound: the row applies to a call whose prompt (the plain
-- input tokens plus the cache write and cache read tokens) has MORE tokens
-- than that. A model with one price has one row with 0. Claude Haiku 5.5 has
-- two rows per period, 0 and 100000, because a prompt over 100,000 tokens is
-- billed at higher rates. A price change for a tiered model must add a row
-- for every tier, because `planner.insert_message` picks the latest
-- `effective_from` first and the tier second.
--
-- The primary key and the checks are in `R__planner.agent_model_price.sql`.
-- The rows are in `R__planner.agent_model_price_seed.sql`.

CREATE TABLE IF NOT EXISTS planner.agent_model_price (
    agent_model_id              VARCHAR(256)             NOT NULL,
    effective_from              TIMESTAMP WITH TIME ZONE NOT NULL,
    prompt_token_count_above    INTEGER                  NOT NULL DEFAULT 0,
    input_usd_per_million       NUMERIC(12, 6)           NOT NULL,
    output_usd_per_million      NUMERIC(12, 6)           NOT NULL,
    cache_write_usd_per_million NUMERIC(12, 6)           NOT NULL,
    cache_read_usd_per_million  NUMERIC(12, 6)           NOT NULL
);
