-- Insert the Bedrock prices of the Claude models the application calls into `planner.agent_model_price`.
--
-- Source: Anthropic's pricing page (https://platform.claude.com/docs/en/about-claude/pricing)
-- and its Bedrock pages, read on 2026-11-11. Those pages do not list Bedrock's
-- own per-token prices, so check them against
-- https://aws.amazon.com/bedrock/pricing/ before treating a total as a bill.
--
-- The prices below are the `global.` prices in US dollars per 1,000,000
-- tokens. A regional inference profile (`us.`, `eu.`, `jp.`) costs 10 percent
-- more, so each model is inserted once per prefix with the global price times
-- the prefix's multiplier. The id with no prefix (`anthropic.claude-...`) is
-- not inserted because the documentation does not say which price it bills at;
-- `planner.insert_message` raises for an id with no row here.
--
-- Claude Sonnet 5.5 and Claude Sonnet 5 cost $2.00 input and $10.00 output,
-- with cache writes at $2.50. A cache read cost $0.20 for both. From
-- 2026-10-07 the Claude Sonnet 5.5 cache read costs $0.10, so that model has
-- two periods and messages stored before that date keep $0.20.
--
-- Claude Haiku 5.5 is priced by prompt length. A prompt of 100,000 tokens or
-- fewer (plain input, cache write and cache read tokens together) costs $0.10
-- input, $0.50 output, $0.125 cache write and $0.01 cache read. A longer
-- prompt costs $0.50, $2.50, $0.625 and $0.05, in the row with
-- `prompt_token_count_above` 100000.
--
-- `effective_from` 1970-01-01 is the start of time. To change a price, add a
-- row with a later `effective_from` (one per tier for a tiered model) and leave
-- the old rows alone. A re-run skips a row that exists (`DO NOTHING`), so
-- editing a rate in this file changes nothing in the database. That is
-- intended: an old price is history.
--
-- This script runs after `R__planner.agent_model_price.sql`, which adds the
-- primary key `ON CONFLICT` needs.

INSERT INTO planner.agent_model_price (
    agent_model_id,
    effective_from,
    prompt_token_count_above,
    input_usd_per_million,
    output_usd_per_million,
    cache_write_usd_per_million,
    cache_read_usd_per_million
)
SELECT
    inference_profile.id_prefix || global_price.base_model_id,
    global_price.effective_from,
    global_price.prompt_token_count_above,
    round(global_price.input_usd_per_million * inference_profile.price_multiplier, 6),
    round(global_price.output_usd_per_million * inference_profile.price_multiplier, 6),
    round(global_price.cache_write_usd_per_million * inference_profile.price_multiplier, 6),
    round(global_price.cache_read_usd_per_million * inference_profile.price_multiplier, 6)
FROM (
    VALUES
        ('anthropic.claude-sonnet-5-5', TIMESTAMPTZ '1970-01-01 00:00:00+00',      0, 2.00,  10.00, 2.50,  0.20),
        ('anthropic.claude-sonnet-5-5', TIMESTAMPTZ '2026-10-07 00:00:00+00',      0, 2.00,  10.00, 2.50,  0.10),
        ('anthropic.claude-sonnet-5',   TIMESTAMPTZ '1970-01-01 00:00:00+00',      0, 2.00,  10.00, 2.50,  0.20),
        ('anthropic.claude-haiku-5-5',  TIMESTAMPTZ '1970-01-01 00:00:00+00',      0, 0.10,   0.50, 0.125, 0.01),
        ('anthropic.claude-haiku-5-5',  TIMESTAMPTZ '1970-01-01 00:00:00+00', 100000, 0.50,   2.50, 0.625, 0.05)
) AS global_price (
    base_model_id,
    effective_from,
    prompt_token_count_above,
    input_usd_per_million,
    output_usd_per_million,
    cache_write_usd_per_million,
    cache_read_usd_per_million
)
CROSS JOIN (
    VALUES
        ('global.', 1.00),
        ('us.',     1.10),
        ('eu.',     1.10),
        ('jp.',     1.10)
) AS inference_profile (id_prefix, price_multiplier)
ON CONFLICT (agent_model_id, effective_from, prompt_token_count_above) DO NOTHING;
