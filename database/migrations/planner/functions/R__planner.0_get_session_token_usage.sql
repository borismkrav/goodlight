-- `planner.get_session_token_usage`: token totals and USD cost for one session.
--
-- A session's turns are its rows in `planner.message`. `_session_id` names the
-- session. Every session, whatever it is about, is totalled here, so the
-- totalling rule exists once.
--
-- Each assistant row is one model call. This function adds the token
-- columns of the session in one query, and adds the `cost_usd` column of the
-- same rows. It does no pricing itself: the database calculated each row's
-- `cost_usd` from the prices stored on that row when the call was saved
-- (`planner.insert_message` copies them from `planner.agent_model_price`). A
-- price change therefore never changes the cost of a session that already
-- happened, and two calls that used different models or different price periods
-- keep the rate each was billed at.
--
-- A row that was not an API call (a user turn, or an assistant sentence the
-- application wrote) has null tokens and a null `cost_usd`, so it adds nothing.
-- An empty session still returns one row of zeros.
--
-- Prompt caching splits a call's input into three counts. `input_tokens` is
-- the part that was not cached. A token written to the cache is
-- `cache_creation_input_tokens` and a token read from it is
-- `cache_read_input_tokens`. The returned `input_tokens` is the whole prompt,
-- the sum of the three counts, so the token count on the screen is the size of
-- what Claude read.
--
-- `AgentService.get_session_token_usage` calls this through
-- `DbService.call_sp_one`. `PlanService`, `UserService`, and `SessionService` all
-- read usage through that method, so every session reports its total the same way.
-- `_session_id` is the argument. A bare `session_id` in a `WHERE` would be the
-- column.
--
-- This is a Flyway repeatable migration (`R__` prefix). Flyway re-runs it
-- whenever the file's contents change, after every versioned script. The
-- `0_` in the file name makes Flyway run it before the other functions:
-- `planner.get_person_session`, `planner.list_person_sessions`, and
-- `planner.list_plan_sessions` are `LANGUAGE sql` and call this function, and
-- Postgres checks a SQL body when the function is created, so this one has to
-- exist first. The DROP line comes first because `CREATE OR REPLACE` cannot change the
-- argument list or the return type.

DROP FUNCTION IF EXISTS planner.get_session_token_usage(text, uuid);
DROP FUNCTION IF EXISTS planner.get_session_token_usage(uuid);

CREATE FUNCTION planner.get_session_token_usage(
    _session_id uuid
)
RETURNS TABLE (
    input_tokens  bigint,
    output_tokens bigint,
    cost_usd      numeric
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        COALESCE(SUM(
            COALESCE(planner.message.input_tokens, 0)
            + COALESCE(planner.message.cache_creation_input_tokens, 0)
            + COALESCE(planner.message.cache_read_input_tokens, 0)
        ), 0),
        COALESCE(SUM(planner.message.output_tokens), 0),
        COALESCE(SUM(planner.message.cost_usd), 0)
    FROM planner.message
    WHERE planner.message.session_id = _session_id;
$$;
