-- `planner.insert_message`: write one turn of a session and return its id.
--
-- `AgentService.append_message` calls this through `DbService.call_sp_one` when
-- a turn is added, so a crash later in the run still leaves the turns that were
-- sent. The call issues `SELECT * FROM planner.insert_message(_session_id => ...,
-- ...)`. Named arguments mean the Python call does not depend on parameter
-- order.
--
-- The caller does not pass `message_id`. The identity column generates it,
-- and ids only grow, so the id is also the order of the turns. Only that id
-- comes back: the caller built the turn and already holds its content, so
-- returning the row would copy the whole turn, which can be a large tool
-- result, back on every message.
--
-- `input_tokens`, `output_tokens`, the two cache token counts, and
-- `agent_model_id` are null together when the turn is not an API call: a user
-- turn, or an assistant sentence the application wrote. On an assistant turn
-- from Claude they are the counts from that response and the Bedrock model id
-- sent on that call. The cache counts are 0 on a call that did not use prompt
-- caching.
--
-- For an API call this function also prices the row. It reads the row of
-- `planner.agent_model_price` for `_agent_model_id` with the latest
-- `effective_from` that is not after `_created_at`, and among that period's
-- tiers the one with the highest `prompt_token_count_above` that is still below
-- the call's prompt length (plain input plus cache write plus cache read
-- tokens), and stores its four rates on the new message. The message keeps those rates, so a later price change
-- does not change what this call cost, and the database calculates
-- `planner.message.cost_usd` from them. A model id with no price in force
-- raises, so a call is never stored at an unknown price or counted as zero
-- dollars. The caller sees `22023` (invalid parameter value). The price list
-- is `R__planner.agent_model_price_seed.sql`.
--
-- `_is_visible_to_user` is false for a turn the application wrote to steer
-- Claude, so `planner.get_messages` can leave it out of the session
-- screen. It has no default: the caller states it on every insert.
--
-- `_message_kind` says how the session screen draws the turn (`text` for an
-- ordinary bubble), and `_message_payload` is the structured data that
-- layout needs, or null. The caller states both on every insert.
--
-- Argument names start with `_` so a name such as `_session_id` is the
-- argument and `session_id` is the column. The body is `plpgsql` because it
-- looks up a price and can raise.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- DROP line comes first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS planner.insert_message(
    uuid, text, jsonb, integer, integer, text, boolean, text, jsonb, timestamp with time zone
);
DROP FUNCTION IF EXISTS planner.insert_message(
    uuid, text, jsonb, integer, integer, integer, integer, text, boolean, text, jsonb,
    timestamp with time zone
);

CREATE FUNCTION planner.insert_message(
    _session_id    uuid,
    _message_role      text,
    _content           jsonb,
    _input_tokens      integer,
    _output_tokens     integer,
    _cache_creation_input_tokens integer,
    _cache_read_input_tokens     integer,
    _agent_model_id     text,
    _is_visible_to_user boolean,
    _message_kind      text,
    _message_payload   jsonb,
    _created_at        timestamp with time zone
)
RETURNS TABLE (message_id bigint)
LANGUAGE plpgsql
AS $$
DECLARE
    -- Stays null on a turn that is not an API call, so its four rates are null.
    model_price planner.agent_model_price%ROWTYPE;
    prompt_token_count bigint;
    stored_message_id bigint;
BEGIN
    IF _agent_model_id IS NOT NULL THEN
        prompt_token_count := COALESCE(_input_tokens, 0)
            + COALESCE(_cache_creation_input_tokens, 0)
            + COALESCE(_cache_read_input_tokens, 0);

        SELECT *
        INTO model_price
        FROM planner.agent_model_price
        WHERE planner.agent_model_price.agent_model_id = _agent_model_id
          AND planner.agent_model_price.effective_from <= _created_at
          AND planner.agent_model_price.prompt_token_count_above < prompt_token_count
        ORDER BY planner.agent_model_price.effective_from DESC,
                 planner.agent_model_price.prompt_token_count_above DESC
        LIMIT 1;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'No Bedrock price is defined for model id %', _agent_model_id
                USING ERRCODE = '22023';
        END IF;
    END IF;

    INSERT INTO planner.message (
        session_id,
        message_role,
        content,
        input_tokens,
        output_tokens,
        cache_creation_input_tokens,
        cache_read_input_tokens,
        agent_model_id,
        input_usd_per_million,
        output_usd_per_million,
        cache_write_usd_per_million,
        cache_read_usd_per_million,
        is_visible_to_user,
        message_kind,
        message_payload,
        created_at
    )
    VALUES (
        _session_id,
        _message_role,
        _content,
        _input_tokens,
        _output_tokens,
        _cache_creation_input_tokens,
        _cache_read_input_tokens,
        _agent_model_id,
        model_price.input_usd_per_million,
        model_price.output_usd_per_million,
        model_price.cache_write_usd_per_million,
        model_price.cache_read_usd_per_million,
        _is_visible_to_user,
        _message_kind,
        _message_payload,
        _created_at
    )
    RETURNING planner.message.message_id INTO stored_message_id;

    RETURN QUERY SELECT stored_message_id;
END;
$$;
