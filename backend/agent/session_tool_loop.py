"""Run Claude's tool loop for a session: call it, run the tools it asks for, repeat.

A session that lets Claude call tools needs the same loop whatever the session is
about: send the stored turns, run each tool Claude asks for, store the results,
and call Claude again until it answers in plain text. `SessionService` runs it for
every session, with or without a plan. The loop and its safety rules live in this
module, apart from the service, so the rules that keep a stored session valid for
the Messages API sit in one short file. Which tools exist, and what each one
does, is decided in `backend/agent/agent_tools/tool_registry_service.py`; the
caller passes the `SessionTool` list it got from there, and the system prompt.
`run_tool_loop` is the loop.
"""

import logging

from anthropic.types import Message
from pydantic import ValidationError

from backend.agent.agent_service import (
    CUT_OFF_TOOL_CALL_ERROR,
    AgentService,
    AgentSession,
    ReplyEffort,
    ToolResultBlock,
    extract_agent_text_from,
    reply_was_cut_off_at_output_limit,
)
from backend.agent.agent_tools.tool_registry_service import (
    SessionTool,
    ToolRefused,
    build_tool_definitions,
)

logger = logging.getLogger(__name__)

# How many times Claude may call tools for one user message. The round after
# the last allowed one must be an answer. A reply the API paused also uses a
# round, so a turn that keeps pausing still ends. A call that comes back as an
# error uses a round too. A message that asks for the whole plan (shots, day
# schedule and kit) takes about thirteen calls, so the limit is twenty, which
# also leaves room to correct a rejected call.
MAX_TOOL_ROUNDS = 20
# The output cap of one call. Claude's thinking and the arguments of a tool
# call both count against it. `suggest_shots` alone can carry ten shots, so
# a cap of 1500 left no room after thinking and cut the call off with empty
# arguments. Only the tokens Claude writes are billed, so a higher cap costs
# nothing on a short reply.
MAX_SESSION_OUTPUT_TOKENS = 8000
# A session answer plans shots, compares gear, and decides which tool to call, so
# it keeps the model's full thinking ("high", the model's own default).
SESSION_REPLY_EFFORT: ReplyEffort = "high"

TOOL_ROUND_LIMIT_ERROR = (
    "The tool limit for this message was reached, so this call was not run. "
    "Answer the user without calling another tool."
)
TOOL_ROUND_LIMIT_MESSAGE = "I could not finish that in one step. Please ask again, or break it into smaller requests."
EMPTY_REPLY_MESSAGE = "Sorry, I have no answer for that. Please try asking another way."


def run_tool_loop(
    *,
    agent_service: AgentService,
    session: AgentSession,
    system: str,
    session_tools: list[SessionTool],
    trailing_system_message: str | None = None,
) -> None:
    """Call Claude until it answers in plain text, running the tools it asks for.

    Every `tool_use` Claude emits is answered with a `tool_result`, because
    the Messages API rejects the next request otherwise. A tool search is
    different: the API runs it and returns its result in the same reply as
    `server_tool_use` and `tool_search_tool_result` blocks, which are stored
    with the reply and never answered here. Parallel tool calls are switched
    off, so each reply holds at most one call of ours. A reply that calls a
    tool is stored hidden, and so is its result.

    A reply with `stop_reason` `pause_turn` means the API stopped its own
    tool work part way. The reply is already stored, so sending the session
    again lets Claude continue from where it stopped. After
    `MAX_TOOL_ROUNDS` rounds, a reply that still asks for a tool gets an
    error result and the session shows a fixed sentence, so the loop always
    ends. When the tool that ran has `ends_the_turn`, the loop also ends
    right after its result is stored, with no further model call.

    A reply with `stop_reason` `max_tokens` ran out of output tokens, so a
    tool call in it may hold only some of its arguments. No tool runs for
    that reply: each call is answered with `CUT_OFF_TOOL_CALL_ERROR` so
    Claude knows to try again with less, and the turn does not end even for
    a tool with `ends_the_turn`, because that tool did not run. The round
    still counts toward `MAX_TOOL_ROUNDS`.

    Args:
        agent_service: Sends each model call and stores each turn.
        session: The session's message list, ending in the user's message.
        system: The system prompt for each call.
        session_tools: The tools Claude may call, from `ToolRegistryService`.
        trailing_system_message: A system message sent after the last turn of
            every call and never stored, such as the current time. It stays out
            of `system` so the cached start of the prompt is the same on every
            message of the session.
    """
    tools_by_name = {session_tool.name: session_tool for session_tool in session_tools}
    tool_definitions = build_tool_definitions(session_tools=session_tools)
    tool_rounds_used = 0
    while True:
        model_response = agent_service.send(
            session=session,
            system=system,
            tools=tool_definitions,
            max_tokens=MAX_SESSION_OUTPUT_TOKENS,
            effort=SESSION_REPLY_EFFORT,
            tool_choice={"type": "auto", "disable_parallel_tool_use": True},
            hide_reply_when_it_calls_a_tool=True,
            cache_prompt=True,
            trailing_system_message=trailing_system_message,
        )
        reply_was_paused = model_response.stop_reason == "pause_turn"
        if reply_was_paused and tool_rounds_used < MAX_TOOL_ROUNDS:
            tool_rounds_used += 1
            continue
        tool_requests = [
            content_block
            for content_block in model_response.content
            if content_block.type == "tool_use"
        ]
        if not tool_requests:
            _store_reply_without_text(
                agent_service=agent_service,
                session=session,
                model_response=model_response,
            )
            return
        if tool_rounds_used >= MAX_TOOL_ROUNDS:
            agent_service.append_tool_results(
                session=session,
                tool_results=[
                    ToolResultBlock(
                        tool_use_id=tool_request.id,
                        text=TOOL_ROUND_LIMIT_ERROR,
                        is_error=True,
                    )
                    for tool_request in tool_requests
                ],
            )
            agent_service.append_message(
                session=session,
                role="assistant",
                is_visible_to_user=True,
                content=TOOL_ROUND_LIMIT_MESSAGE,
            )
            return
        reply_was_cut_off = reply_was_cut_off_at_output_limit(
            model_response=model_response
        )
        if reply_was_cut_off:
            tool_results = [
                ToolResultBlock(
                    tool_use_id=tool_request.id,
                    text=CUT_OFF_TOOL_CALL_ERROR,
                    is_error=True,
                )
                for tool_request in tool_requests
            ]
        else:
            tool_results = [
                _run_tool(
                    tools_by_name=tools_by_name,
                    tool_use_id=tool_request.id,
                    tool_name=tool_request.name,
                    tool_arguments=tool_request.input,
                )
                for tool_request in tool_requests
            ]
        agent_service.append_tool_results(session=session, tool_results=tool_results)
        tool_rounds_used += 1
        a_tool_that_ends_the_turn_ran = not reply_was_cut_off and any(
            tools_by_name[tool_request.name].ends_the_turn
            for tool_request in tool_requests
            if tool_request.name in tools_by_name
        )
        if a_tool_that_ends_the_turn_ran:
            return


def _run_tool(
    *,
    tools_by_name: dict[str, SessionTool],
    tool_use_id: str,
    tool_name: str,
    tool_arguments: object,
) -> ToolResultBlock:
    """Run one tool call and return its answer, never raising.

    Whatever goes wrong becomes an error result for Claude. If this function
    raised instead, the stored `tool_use` would have no `tool_result`, and
    every later request for this session would be rejected by the API.

    Args:
        tools_by_name: The tools offered for this message.
        tool_use_id: The id on the `tool_use` block being answered.
        tool_name: The tool Claude named.
        tool_arguments: The arguments Claude sent.

    Returns:
        The result text, marked as an error when the tool refused or failed.
    """
    session_tool = tools_by_name.get(tool_name)
    if session_tool is None:
        return ToolResultBlock(
            tool_use_id=tool_use_id,
            text=f"Unknown tool {tool_name!r}.",
            is_error=True,
        )
    try:
        tool_input = session_tool.input_model.model_validate(obj=tool_arguments)
    except ValidationError as validation_error:
        return ToolResultBlock(
            tool_use_id=tool_use_id,
            text=f"Invalid arguments: {validation_error}",
            is_error=True,
        )
    try:
        result_text = session_tool.handler(tool_input=tool_input)
    except ToolRefused as refusal:
        return ToolResultBlock(
            tool_use_id=tool_use_id, text=refusal.detail, is_error=True
        )
    except Exception:
        logger.exception(msg=f"Session tool {tool_name} failed")
        return ToolResultBlock(
            tool_use_id=tool_use_id,
            text="The tool failed unexpectedly. Tell the user it could not be done.",
            is_error=True,
        )
    return ToolResultBlock(tool_use_id=tool_use_id, text=result_text)


def _store_reply_without_text(
    *,
    agent_service: AgentService,
    session: AgentSession,
    model_response: Message,
) -> None:
    """Say so in the session when Claude's final reply has no text.

    `AgentService.send` already stored the reply. A reply with no tool call
    and no text would leave the user with nothing after their message, so a
    fixed sentence is stored as the application's own turn.

    Args:
        agent_service: Stores the sentence.
        session: The session's message list.
        model_response: Claude's final reply.
    """
    if extract_agent_text_from(model_response=model_response) is not None:
        return
    agent_service.append_message(
        session=session,
        role="assistant",
        is_visible_to_user=True,
        content=EMPTY_REPLY_MESSAGE,
    )
