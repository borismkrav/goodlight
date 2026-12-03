"""Build the Claude client and store every message the app sends.

`AgentService` mints the short-lived Bedrock token, calls `messages.create`,
and owns the session turn rows: it stores each turn and reads the turns and token
totals back for the session screens. A session is a row in `planner.session`, and its
turns are stored under that `session_id` in `planner.message`. Every session uses
that one table, whether it is about a plan, about the person's gear, or about
nothing yet. `ShootScheduleService`, `LocationCandidateService`, `UserService`,
and `SessionService` call `send` for schedule extraction, place suggestions,
questions, and session answers, so every turn lands in that table no matter which
step asked for it. An assistant turn also stores the token counts and the
Bedrock model id from that API call. `AgentSession` holds one session's message list
and names its session. That list cannot live on this service, because one service
is shared by concurrent requests. `SessionNotFound` is what a route's service
raises when the `session_id` in a URL does not belong to the plan or person in the
same URL.

`SessionService` also uses `send` for its tool loop, and `append_tool_results` to
answer the tools Claude called. The one call that stores nothing is
`send_without_storing`, which `AgentArchetypeService` uses for the Agent
settings page's preview reply, because that exchange belongs to no session.

The schedule, place, and gear services also share the "force one tool call" loop,
`send_forced_tool`. It asks Claude to call one tool, validates the arguments
with a pydantic model, and sends a correction back when they are wrong.
`RejectedToolCall` carries the problem text and the tool call id of a reply
that did not validate, and `build_correction_content` turns it into the
user turn that goes back to Claude. `extract_agent_text_from` joins the text
blocks of a plain-text reply.

The tool loop turns on prompt caching (`send(cache_prompt=True)`), because it
sends the same tools, system prompt, and growing session on every round. Claude
then reports how many input tokens were written to and read from its cache,
and each assistant turn stores both counts, because the three kinds of input
token are priced differently.

The model thinks before it answers on every call (adaptive thinking, which the
model turns on by itself), and that thinking counts toward the same output cap
as the reply. Each caller therefore passes a `ReplyEffort`, sent as
`output_config.effort`, which sets how long the model may think. A step that only
copies fields or writes one question uses "low"; a step that weighs options uses
"high". Without it the model thinks at its default ("high"), and a small cap such
as the schedule step's filled up with thinking before the tool call was written,
so every attempt was cut off and the plan failed.

A reply can also stop because it used up `max_tokens`, the output cap of the
call. The API then returns the tool call it had written so far, often with
empty arguments. `reply_was_cut_off_at_output_limit` detects that case and
`CUT_OFF_TOOL_CALL_ERROR` is the text Claude reads for it, so both tool loops
tell Claude the real reason instead of a validation error about missing fields.
"""

import os
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Literal, TypeVar
from uuid import UUID

from anthropic import Anthropic
from anthropic.types import Message
from aws_bedrock_token_generator import provide_token
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ValidationError

from backend.agent.agent_config_service import AgentSettingsService
from backend.agent.agent_tools.tool_schema import (
    build_tool_input_schema,
    forbid_extra_properties,
)
from backend.bin.db_service import DbService
from backend.schemas.models import (
    MessageKind,
    SessionMessage,
    StoredMessage,
    TokenUsage,
)

ToolInput = TypeVar("ToolInput", bound=BaseModel)

# How long the model may think before it replies, sent as `output_config.effort`.
# Every call states it, so no step silently runs at the model's default.
ReplyEffort = Literal["low", "medium", "high"]

# The cache marker Claude's prompt caching reads. The cache lives for five
# minutes and each read renews it, which is longer than the pause between two
# model calls inside one session message.
PROMPT_CACHE_BREAKPOINT = {"type": "ephemeral"}

# The Bedrock token is valid far longer than this. The client is rebuilt
# this often so a long-running process never sends an expired token.
CLIENT_REFRESH_SECONDS = 10 * 60

# What Claude reads when a reply hit the output cap in the middle of a tool
# call. Without it, the arguments the API returned (often `{}`) fail
# validation and Claude is told that fields are missing, which is not why the
# call failed, so it repeats the same long reply.
CUT_OFF_TOOL_CALL_ERROR = (
    "Your reply reached the output token limit before this tool call was "
    "complete, so the tool did not run. Call it again with fewer or shorter "
    "items, and keep any reasoning brief."
)


class SessionNotFound(Exception):
    """Raised when a session id does not belong to the plan or person in the URL.

    A session owned by someone else is reported as missing, so a caller cannot
    learn that another plan's session id exists.
    """


class ToolCallRejected(Exception):
    """Raised when Claude never returned valid arguments for a forced tool.

    Each step subclasses this so its caller can catch the failure by name.

    Attributes:
        detail: The validation error or the missing-tool reason from the
            last attempt.
    """

    def __init__(self, detail: str) -> None:
        """Keep the reason the last attempt was rejected.

        Args:
            detail: The validation error or the missing-tool reason.
        """
        self.detail = detail
        super().__init__(detail)


class ToolResultBlock(BaseModel):
    """The answer to one tool call, before it is stored as a `tool_result` block.

    Attributes:
        tool_use_id: The id on the `tool_use` block being answered.
        text: The result text Claude reads.
        is_error: True when the tool refused or failed, so Claude knows the
            text is a reason and not data.
    """

    tool_use_id: str
    text: str
    is_error: bool = False


class RejectedToolCall(BaseModel):
    """One reply whose tool call did not validate, or did not happen.

    A step that forces a tool returns this instead of its result so the
    caller can send `build_correction_content` and ask again.

    Attributes:
        detail: The validation error or the missing-tool reason.
        tool_use_id: The id on the rejected tool block, or None when the
            model did not call the tool.
    """

    detail: str
    tool_use_id: str | None


def build_system_blocks_with_cache_breakpoint(
    *, system: str
) -> list[dict[str, object]]:
    """Return the system prompt as one text block that ends a cached prefix.

    Claude builds the prompt in the order tools, system prompt, then messages,
    and a cache breakpoint caches everything before it. A breakpoint on the
    system block therefore caches the tool definitions and the system prompt
    together, which are identical on every call of one session message.

    Args:
        system: The system prompt for this call.

    Returns:
        The `system` argument of `messages.create`, as a list of one block.
    """
    return [{"type": "text", "text": system, "cache_control": PROMPT_CACHE_BREAKPOINT}]


def build_messages_with_cache_breakpoint(
    *, messages: list[dict[str, object]]
) -> list[dict[str, object]]:
    """Copy the turns and mark the end of the last one as the end of a cached prefix.

    Each round of a tool loop sends the whole session again plus one new turn.
    A breakpoint on the last block of the newest turn lets the next round read
    every earlier turn from the cache and pay full price only for the turns
    added since. Only the last turn is copied and changed, so the stored turns
    and the session's own message list stay untouched.

    Args:
        messages: The turns for one call, oldest first.

    Returns:
        The same turns, with the cache marker on the last block of the last
        turn. The list is returned as it is when the last turn has no content
        to mark.
    """
    if not messages:
        return messages
    last_message = messages[-1]
    last_content = last_message["content"]
    if isinstance(last_content, str) and last_content:
        marked_content: list[dict[str, object]] = [
            {
                "type": "text",
                "text": last_content,
                "cache_control": PROMPT_CACHE_BREAKPOINT,
            }
        ]
    elif isinstance(last_content, list) and last_content:
        last_block = {**last_content[-1], "cache_control": PROMPT_CACHE_BREAKPOINT}
        marked_content = [*last_content[:-1], last_block]
    else:
        return messages
    return [*messages[:-1], {**last_message, "content": marked_content}]


def build_correction_content(
    *, tool_use_id: str | None, rejection_detail: str
) -> str | list[dict[str, object]]:
    """Build the user turn that tells Claude its tool call was rejected.

    The Messages API rejects the next request when a `tool_use` block has
    no matching `tool_result`. A reply that called the tool is answered with
    an error `tool_result` that carries the same id. A reply that did not
    call the tool gets a plain sentence. The text is the validation error,
    so the next reply can change its arguments.

    Args:
        tool_use_id: The id on the rejected tool block, or None when the
            model did not call the tool.
        rejection_detail: The validation error or the missing-tool reason.

    Returns:
        The text or `tool_result` blocks for the correction turn.
    """
    if tool_use_id is None:
        return rejection_detail
    return [
        {
            "type": "tool_result",
            "tool_use_id": tool_use_id,
            "content": rejection_detail,
            "is_error": True,
        }
    ]


def reply_was_cut_off_at_output_limit(*, model_response: Message) -> bool:
    """Say whether Claude's reply stopped because it used up `max_tokens`.

    Thinking and tool arguments share one output cap. When the cap runs out
    in the middle of a tool call, the API still returns a `tool_use` block,
    holding only the arguments it had finished writing (often `{}`). Running
    the tool on those arguments would blame Claude for missing fields it
    never got to write, so the tool loops check this first.

    Args:
        model_response: The Claude reply to read.

    Returns:
        True when the reply's `stop_reason` is `max_tokens`.
    """
    return model_response.stop_reason == "max_tokens"


def extract_agent_text_from(model_response: Message) -> str | None:
    """Join the non-blank text blocks of a reply.

    Args:
        model_response: The Claude reply to read.

    Returns:
        The text blocks joined by newlines, or None when the reply has none.
    """
    text_parts = [
        content_block.text.strip()
        for content_block in model_response.content
        if content_block.type == "text" and content_block.text.strip()
    ]
    if not text_parts:
        return None
    return "\n".join(text_parts)


def message_text(*, content: object) -> str | None:
    """Join the non-blank text in one stored turn.

    A stored turn is a string or a list of content blocks. Tool blocks and
    blank text are skipped.

    Args:
        content: The `content` value stored for one turn.

    Returns:
        The text joined by newlines, or None when the turn has none.
    """
    if isinstance(content, str):
        return content.strip() or None
    if not isinstance(content, list):
        return None
    text_parts = [
        block["text"].strip()
        for block in content
        if isinstance(block, dict)
        and block.get("type") == "text"
        and isinstance(block.get("text"), str)
        and block["text"].strip()
    ]
    return "\n".join(text_parts) or None


class AgentSession:
    """One session's Claude messages, in the order they were stored.

    `AgentService` appends turns here and reads them back on the next `send`.
    The database orders each stored turn, so this object only needs to know
    which session to write under: the `session_id`. Two `AgentSession` objects for the
    same session would each hold a different copy of the message list, so the
    caller keeps one per request.

    Attributes:
        session_id: The `planner.session` row the turns are
            stored under.
        messages: The turns the next `messages.create` replays, in order.
    """

    def __init__(self, *, session_id: UUID) -> None:
        """Start an empty message list for one session.

        Args:
            session_id: The session the turns are stored under.
        """
        self.session_id = session_id
        self.messages: list[dict[str, object]] = []


class AgentService:
    """Call Claude and write that call onto its session.

    Production constructs this with only `db_service`. The first `send`
    reads AWS settings and mints a Bedrock token, so a process that only
    loads a plan does not need those settings. Tests pass `model_id`
    and `claude_client_factory` and no settings. The factory must return
    the same client on every call when a scripted reply list has to
    advance, because `send` builds a client for every `messages.create`.
    """

    def __init__(
        self,
        *,
        db_service: DbService,
        model_id: str | None = None,
        settings: AgentSettingsService | None = None,
        claude_client_factory: Callable[[], Anthropic] | None = None,
    ) -> None:
        """Store how to reach Claude and where to write the call.

        Nothing is contacted here. `send` builds the client so a process
        that only reads plans does not mint a token.

        Args:
            db_service: Runs the stored functions that read and write session turns.
            model_id: The Bedrock model id sent on `messages.create`. When
                omitted, the first `send` reads it from the environment.
            settings: Region and bearer token for `build`. When omitted,
                `build` reads them from the environment on the first call.
            claude_client_factory: Builds the client for one `send`. Tests
                pass this so `build` is not called.
        """
        self._db_service = db_service
        self._model_id = model_id
        self._settings = settings
        self._claude_client_factory = claude_client_factory
        self._cached_client: Anthropic | None = None
        self._cached_client_built_at = 0.0
        self._client_lock = threading.Lock()

    def build(self) -> Anthropic:
        """Return an `Anthropic` client pointed at the Bedrock runtime endpoint.

        `provide_token` (from `aws_bedrock_token_generator`) reads `AWS_REGION`
        and `AWS_BEARER_TOKEN_BEDROCK`, so those are set here from `AgentSettingsService`
        right before the client is created. The endpoint is passed to the
        client directly. The short-lived token it returns
        is used as the API key, which is how Bedrock authenticates the
        Anthropic-compatible endpoint.

        Returns:
            A client whose `messages.create` calls Claude on Bedrock.
        """
        settings = self._settings_for_call()
        os.environ["AWS_REGION"] = settings.aws_region
        os.environ["AWS_BEARER_TOKEN_BEDROCK"] = settings.aws_bearer_token_bedrock
        return Anthropic(
            api_key=provide_token(region=settings.aws_region),
            base_url=(
                f"https://bedrock-runtime.{settings.aws_region}.amazonaws.com/anthropic"
            ),
        )

    def reload_session(self, *, session_id: UUID) -> AgentSession:
        """Rebuild the message list for a session from the stored turns.

        A follow-up request does not have the list built when the session was
        started. Loading the stored turns lets the next `send` replay
        everything Claude has already seen. A session with no stored turns, such
        as a person's first gear message, comes back empty.

        Args:
            session_id: The session whose turns to load.

        Returns:
            A session holding every stored turn, oldest first.
        """
        session = AgentSession(session_id=session_id)
        stored_messages = self.list_messages(
            session_id=session_id,
            only_visible_to_user=False,
        )
        replay_messages: list[dict[str, object]] = []
        for stored_message in stored_messages:
            replay_messages.append(self._replay_message(stored_message=stored_message))
        session.messages = replay_messages
        return session

    def list_messages(
        self, *, session_id: UUID, only_visible_to_user: bool
    ) -> list[SessionMessage]:
        """Return one session's stored turns in the order they were stored.

        A later HTTP request reloads these rows. The session screen reads the full
        `SessionMessage`, including token counts and `created_at`. Claude only
        receives `role` and `content`, and `reload_session` does that mapping, so
        this method has one return shape for the row. The session screen asks for
        visible turns only. Claude must see every turn, including the ones the
        application wrote to steer it, so `reload_session` asks for all of them.

        Args:
            session_id: The session whose turns to load.
            only_visible_to_user: True to skip turns stored with
                `is_visible_to_user` false.

        Returns:
            One `SessionMessage` per turn, oldest first.
        """
        return self._db_service.call_sp_many(
            sp_name="planner.get_messages",
            parameters={
                "_session_id": session_id,
                "_only_visible_to_user": only_visible_to_user,
            },
            row_model=SessionMessage,
        )

    def get_session_token_usage(self, *, session_id: UUID) -> TokenUsage:
        """Return one session's token totals and USD cost.

        `planner.get_session_token_usage` adds the token columns and the
        `cost_usd` column of the session's rows. The database calculated each
        row's `cost_usd` from the prices stored on that row when the call was
        saved, so a later price change does not alter this total. A new model
        is a row in `planner.agent_model_price`, not a change here.
        `PlanService`, `UserService`, and `SessionService` read the totals
        through this method when they build the session payload.

        Args:
            session_id: The session whose turns to add up.

        Returns:
            The input total, the output total, and the USD cost.

        Raises:
            UnexpectedRowCount: The function returned a number of rows other
                than one.
        """
        return self._db_service.call_sp_one(
            sp_name="planner.get_session_token_usage",
            parameters={"_session_id": session_id},
            row_model=TokenUsage,
        )

    def _replay_message(self, *, stored_message: SessionMessage) -> dict[str, object]:
        """Copy the fields Claude receives from one stored turn.

        `SessionMessage` also holds token counts and `created_at`. Sending
        those on the next `messages.create` would put billing fields into
        the prompt. Claude only reads `role` and `content`.

        Args:
            stored_message: One turn loaded from `planner.message`.

        Returns:
            The `role` and `content` dictionary the next Claude call replays.
        """
        return {
            "role": stored_message.message_role,
            "content": stored_message.content,
        }

    def append_message(
        self,
        *,
        session: AgentSession,
        role: Literal["user", "assistant"],
        content: str | list[dict[str, object]],
        is_visible_to_user: bool,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        cache_creation_input_tokens: int | None = None,
        cache_read_input_tokens: int | None = None,
        agent_model_id: str | None = None,
        message_kind: MessageKind = "text",
        message_payload: dict[str, object] | None = None,
    ) -> None:
        """Add one turn to the list sent to Claude and store it in the database.

        The list is what the next `send` replays. `planner.insert_message`
        writes the row in the same step, so a crash
        before the next model call still leaves this turn. The database
        assigns `message_id`, which also orders the turns, and `created_at`
        is the time this method stores the turn. Token counts and `agent_model_id` are stored on an
        assistant turn that came from `send`, which is one API call. An
        assistant sentence the application writes, and every user turn,
        leave those five empty, because Claude did not produce them. The
        model id is the one `send` passed to `messages.create`.
        `planner.insert_message` looks up that model's current price in
        `planner.agent_model_price` and stores it on the row, and raises when
        the model has no price, so the call that used it is not stored.

        Args:
            session: The session's message list.
            role: `user` for a request or a tool result, `assistant` for a
                Claude reply or a sentence the application wrote.
            content: The text or blocks for this turn.
            is_visible_to_user: False for a turn the application wrote to
                steer Claude (a search request, a tool result, a
                correction). The session screen skips it; Claude still
                receives it. The caller must state it on every call.
            input_tokens: Input tokens billed for this API call. Empty when
                the turn is not an API call.
            output_tokens: Output tokens billed for this API call. Empty when
                the turn is not an API call.
            cache_creation_input_tokens: Input tokens written to the prompt
                cache on this API call, which cost more than a normal input
                token. Empty when the turn is not an API call.
            cache_read_input_tokens: Input tokens read from the prompt cache
                on this API call, which cost far less than a normal input
                token. Empty when the turn is not an API call.
            agent_model_id: The Bedrock model id sent on this API call.
                Empty when the turn is not an API call.
            message_kind: How the session screen draws the turn. `text` is an
                ordinary bubble. The kind is stored but never sent to Claude.
            message_payload: Structured data for a non-`text` kind, stored
                as JSON and never sent to Claude.
        """
        session.messages.append({"role": role, "content": content})
        self._db_service.call_sp_one(
            sp_name="planner.insert_message",
            parameters={
                "_session_id": session.session_id,
                "_message_role": role,
                "_content": Jsonb(obj=content),
                "_input_tokens": input_tokens,
                "_output_tokens": output_tokens,
                "_cache_creation_input_tokens": cache_creation_input_tokens,
                "_cache_read_input_tokens": cache_read_input_tokens,
                "_agent_model_id": agent_model_id,
                "_is_visible_to_user": is_visible_to_user,
                "_message_kind": message_kind,
                "_message_payload": (
                    None if message_payload is None else Jsonb(obj=message_payload)
                ),
                "_created_at": datetime.now(tz=UTC),
            },
            row_model=StoredMessage,
        )

    def append_tool_result(
        self,
        *,
        session: AgentSession,
        tool_use_id: str,
        text: str,
    ) -> None:
        """Answer a tool call with a hidden `tool_result` turn.

        Every `tool_use` block Claude emits must be followed by a
        `tool_result` with the same `tool_use_id`. If one is missing, the
        Messages API returns an error on the next request. So call this once
        for every tool call you accept, even if the result is just a short
        confirmation message. The turn is hidden from the user; only Claude
        reads it.

        Args:
            session: The session's message list.
            tool_use_id: The id on the tool block being answered.
            text: The result text Claude reads.
        """
        self.append_message(
            session=session,
            role="user",
            is_visible_to_user=False,
            content=[
                {"type": "tool_result", "tool_use_id": tool_use_id, "content": text}
            ],
        )

    def append_tool_results(
        self,
        *,
        session: AgentSession,
        tool_results: list[ToolResultBlock],
    ) -> None:
        """Answer every tool call of one Claude reply with one hidden turn.

        One Claude reply can contain several `tool_use` blocks (requests to
        run a tool). Each one must be answered by a `tool_result` block, and
        the Messages API requires all of those answers to sit together in
        the single user turn right after the reply. If a call were answered
        in its own turn, as `append_tool_result` does for one call, the
        other calls would have no answer in the next turn and the API would
        reject the request. So this method puts every answer into one turn.

        A tool call that failed is answered with `is_error` true, so Claude
        reads the reason and can correct itself or tell the user. The turn
        is hidden from the user; only Claude reads it.

        Args:
            session: The session's message list.
            tool_results: One answer for each `tool_use` block of the reply.
        """
        result_blocks: list[dict[str, object]] = []
        for tool_result in tool_results:
            result_block: dict[str, object] = {
                "type": "tool_result",
                "tool_use_id": tool_result.tool_use_id,
                "content": tool_result.text,
            }
            if tool_result.is_error:
                result_block["is_error"] = True
            result_blocks.append(result_block)
        self.append_message(
            session=session,
            role="user",
            is_visible_to_user=False,
            content=result_blocks,
        )

    def send_forced_tool(
        self,
        *,
        session: AgentSession,
        system: str,
        tool_name: str,
        tool_description: str,
        input_model: type[ToolInput],
        max_tokens: int,
        effort: ReplyEffort,
        max_attempts: int,
        rejection_error: type[ToolCallRejected] = ToolCallRejected,
    ) -> tuple[ToolInput, str]:
        """Make Claude call one tool and return its validated arguments.

        Arguments that fail `input_model`, or a reply that never calls the
        tool, are answered with a correction turn and the call is repeated,
        up to `max_attempts` calls in total. A valid reply is not answered
        here. The caller answers it with `append_tool_result`, because the
        result text often depends on what the caller does next.

        Args:
            session: The session's message list.
            system: The system prompt for each call.
            tool_name: The tool Claude is told to call. The model rejects a
                forced tool choice, so the system prompt asks for it and a
                reply without it is retried. Parallel calls are switched off
                because the caller answers one tool call per reply, and the
                API rejects a reply whose other calls have no result.
            tool_description: What the tool does, shown to Claude.
            input_model: The pydantic model the arguments must match. Its
                schema is what Claude is shown.
            max_tokens: The output token cap for each call, thinking included.
            effort: How long the model may think on each call.
            max_attempts: How many calls to make before giving up.
            rejection_error: The exception to raise when every attempt fails.

        Returns:
            The validated arguments and the id of the tool call that carried
            them.

        Raises:
            ToolCallRejected: Or `rejection_error`, when no attempt returned
                valid arguments.
        """
        tools = [
            {
                "name": tool_name,
                "description": tool_description,
                "input_schema": forbid_extra_properties(
                    node=build_tool_input_schema(input_model=input_model)
                ),
                "strict": True,
            }
        ]
        rejection_detail = f"model did not call {tool_name}"
        for _ in range(max_attempts):
            model_response = self.send(
                session=session,
                system=f"{system}\n\nReply only by calling the {tool_name} tool.",
                tools=tools,
                tool_choice={"type": "auto", "disable_parallel_tool_use": True},
                max_tokens=max_tokens,
                effort=effort,
            )
            reply = self._read_tool_call(
                model_response=model_response,
                tool_name=tool_name,
                input_model=input_model,
            )
            if not isinstance(reply, RejectedToolCall):
                return reply
            rejection_detail = reply.detail
            self.append_message(
                session=session,
                role="user",
                is_visible_to_user=False,
                content=build_correction_content(
                    tool_use_id=reply.tool_use_id,
                    rejection_detail=reply.detail,
                ),
            )
        raise rejection_error(rejection_detail)

    def _read_tool_call(
        self,
        *,
        model_response: Message,
        tool_name: str,
        input_model: type[ToolInput],
    ) -> tuple[ToolInput, str] | RejectedToolCall:
        """Validate the first call to `tool_name` on one reply.

        A reply that hit the output cap is rejected with
        `CUT_OFF_TOOL_CALL_ERROR` before validation, because its arguments are
        only the part Claude finished writing and a validation error would
        give Claude the wrong reason.

        Args:
            model_response: The Claude reply to read.
            tool_name: The tool Claude was forced to call.
            input_model: The pydantic model the arguments must match.

        Returns:
            The arguments and the tool call id, or the problem text and the
            tool call id (None when the tool was not called).
        """
        reply_was_cut_off = reply_was_cut_off_at_output_limit(
            model_response=model_response
        )
        for content_block in model_response.content:
            if content_block.type != "tool_use" or content_block.name != tool_name:
                continue
            if reply_was_cut_off:
                return RejectedToolCall(
                    detail=CUT_OFF_TOOL_CALL_ERROR, tool_use_id=content_block.id
                )
            try:
                return (
                    input_model.model_validate(obj=content_block.input),
                    content_block.id,
                )
            except ValidationError as validation_error:
                return RejectedToolCall(
                    detail=str(validation_error), tool_use_id=content_block.id
                )
        return RejectedToolCall(
            detail=f"model did not call {tool_name}", tool_use_id=None
        )

    def send(
        self,
        *,
        session: AgentSession,
        system: str,
        tools: list[dict[str, object]] | None = None,
        max_tokens: int,
        effort: ReplyEffort,
        tool_choice: dict[str, object] | None = None,
        hide_reply_when_it_calls_a_tool: bool = False,
        cache_prompt: bool = False,
        trailing_system_message: str | None = None,
    ) -> Message:
        """Call Claude with the stored turns and write the response.

        The client is built on this call so the Bedrock token is minted for
        this `messages.create`. The message list is copied first. The session
        keeps growing after the call returns, and the API request must stay the
        turns that existed when it was sent. The assistant turn, including the
        token counts and the Bedrock model id sent on this call, is written to
        the session's message table before the caller continues. A crash after
        this method returns still leaves that turn. The stored id is the one
        sent on `messages.create`, which is the model Bedrock billed.
        `tool_choice` is omitted when the caller does not force a tool, because
        the API rejects a null choice. A reply that calls a tool is an internal
        step: the user reads the answer that follows it, not the call.
        `run_tool_loop` passes `hide_reply_when_it_calls_a_tool` so that turn
        is stored hidden. Claude still receives it when the session is replayed, which the
        API needs to accept the `tool_result` that follows. An assistant turn
        with no content, stored when Claude returned an empty reply, is left
        out of the copy so it cannot make a later call fail.

        Args:
            session: The session's message list.
            system: The system prompt for this call.
            tools: The tool definitions Claude may call. None omits tools,
                which is how a question is requested as plain text.
            max_tokens: The output token cap for this call, thinking included.
            effort: How long the model may think before it replies.
            tool_choice: A forced tool, when the caller requires one.
            hide_reply_when_it_calls_a_tool: True to store a reply that holds a
                `tool_use` block as hidden. A reply with no tool call is always
                visible.
            cache_prompt: True to turn on prompt caching for this call. The
                tools, the system prompt, and every turn but the newest are
                then read from Claude's cache when an earlier call sent the
                same start of the prompt. Only a tool loop turns it on: its
                rounds re-send an unchanged prompt a few seconds apart. A
                single call writes the cache and never reads it back, and a
                cache write costs 25 percent more than a normal input token.
            trailing_system_message: A system message sent after the last
                turn of this call only, and never stored. It holds the one
                fact that changes on every message, the current time. Sent
                at the end, after the cache marker, it cannot change the
                cached start of the prompt, so the next message in the session
                still reads that start from the cache. A system prompt that
                contained the time would differ on every message and make
                every cache read miss.

        Returns:
            The Claude reply, including the tool calls and token usage.
        """
        claude_client = self._anthropic_client()
        messages_without_thinking = self._without_thinking_blocks(
            messages=session.messages
        )
        messages_for_this_call = self._without_assistant_turns_with_no_content(
            messages=messages_without_thinking
        )
        model_id = self._model_id_for_call()
        model_response = self._create_message(
            claude_client=claude_client,
            model_id=model_id,
            max_tokens=max_tokens,
            effort=effort,
            system=system,
            tools=tools,
            tool_choice=tool_choice,
            messages_for_this_call=messages_for_this_call,
            cache_prompt=cache_prompt,
            trailing_system_message=trailing_system_message,
        )
        reply_calls_a_tool = any(
            content_block.type == "tool_use" for content_block in model_response.content
        )
        self.append_message(
            session=session,
            role="assistant",
            content=self._assistant_content_blocks(model_response=model_response),
            is_visible_to_user=not (
                hide_reply_when_it_calls_a_tool and reply_calls_a_tool
            ),
            input_tokens=model_response.usage.input_tokens,
            output_tokens=model_response.usage.output_tokens,
            cache_creation_input_tokens=model_response.usage.cache_creation_input_tokens
            or 0,
            cache_read_input_tokens=model_response.usage.cache_read_input_tokens or 0,
            agent_model_id=model_id,
        )
        return model_response

    def send_without_storing(
        self, *, system: str, user_message: str, max_tokens: int, effort: ReplyEffort
    ) -> Message:
        """Call Claude with one user message and store nothing.

        The Agent settings page previews a personality by sending one
        message the person typed. That exchange belongs to no session, so no
        turn is written and its tokens are not counted in any session's cost.
        No tools are sent, so the reply is plain text.

        Args:
            system: The system prompt for this call.
            user_message: The one user turn of this call.
            max_tokens: The output token cap for this call, thinking included.
            effort: How long the model may think before it replies.

        Returns:
            The Claude reply.
        """
        return self._create_message(
            claude_client=self._anthropic_client(),
            model_id=self._model_id_for_call(),
            max_tokens=max_tokens,
            effort=effort,
            system=system,
            tools=None,
            tool_choice=None,
            messages_for_this_call=[{"role": "user", "content": user_message}],
        )

    @staticmethod
    def _without_thinking_blocks(
        *, messages: list[dict[str, object]]
    ) -> list[dict[str, object]]:
        """Copy the turns for one request, leaving out Claude's thinking blocks.

        The model signs each thinking block against the system prompt and the
        tool list of the call that produced it. This service changes both
        from one step to the next (the schedule extraction, the follow-up
        question, the place suggestions), so a stored thinking block fails
        the signature check when it is replayed under a different prompt and
        the API answers 400. The reply never needs its earlier reasoning to
        continue, so the blocks are dropped from the copy. The stored turns
        are not changed.

        Args:
            messages: The session's turns, oldest first.

        Returns:
            A new list in which an assistant turn has no `thinking` or
            `redacted_thinking` block. Other turns are returned as they are.
        """
        messages_without_thinking: list[dict[str, object]] = []
        for message in messages:
            content = message["content"]
            if message["role"] == "assistant" and isinstance(content, list):
                content = [
                    content_block
                    for content_block in content
                    if content_block.get("type")
                    not in ("thinking", "redacted_thinking")
                ]
                message = {**message, "content": content}
            messages_without_thinking.append(message)
        return messages_without_thinking

    @staticmethod
    def _without_assistant_turns_with_no_content(
        *, messages: list[dict[str, object]]
    ) -> list[dict[str, object]]:
        """Copy the turns for one request, leaving out assistant turns that hold nothing to replay.

        Claude sometimes replies with no content, or with only thinking blocks,
        which `_without_thinking_blocks` removes. The API rejects an assistant
        turn with empty content with a 400, so one such turn stored in a session
        would make every later call on that session fail. The turn is skipped in
        the copy only, so its token counts stay in the session's cost.

        Args:
            messages: The session's turns, oldest first, with thinking blocks
                already removed.

        Returns:
            A new list without the assistant turns whose content is an empty
            list or an empty string.
        """
        messages_with_content: list[dict[str, object]] = []
        for message in messages:
            is_assistant_turn = message["role"] == "assistant"
            turn_has_no_content = not message["content"]
            if is_assistant_turn and turn_has_no_content:
                continue
            messages_with_content.append(message)
        return messages_with_content

    def _create_message(
        self,
        *,
        claude_client: Anthropic,
        model_id: str,
        max_tokens: int,
        effort: ReplyEffort,
        system: str,
        tools: list[dict[str, object]] | None,
        tool_choice: dict[str, object] | None,
        messages_for_this_call: list[dict[str, object]],
        cache_prompt: bool = False,
        trailing_system_message: str | None = None,
    ) -> Message:
        """Call `messages.create` with tools only when the caller passed them.

        A follow-up question has no tools. Sending an empty tool list makes
        the API expect a tool call. Omitting the argument lets the reply be
        a sentence. `tool_choice` is sent only together with tools, because
        the API rejects a choice when no tools were offered.

        Args:
            claude_client: The client that sends this call.
            model_id: The Bedrock model id.
            max_tokens: The output token cap for this call, thinking included.
            effort: How long the model may think, sent as `output_config.effort`.
            system: The system prompt for this call.
            tools: The tool definitions, or None when the reply should be text.
            tool_choice: A forced tool, when the caller requires one.
            messages_for_this_call: The turns that existed when the call started.
            cache_prompt: True to mark the end of the system prompt and the end
                of the newest turn as cache breakpoints, so Claude reads the
                unchanged start of the prompt from its cache. Claude renders
                the tools before the system prompt, so the system marker
                covers the tools too. False sends the plain request.
            trailing_system_message: A system message added after the last
                turn, or None. It goes after the cache marker, so it is never
                part of the cached prefix. The API accepts a system message
                only after a user turn, so it is left out when the last turn
                is a reply of Claude's, as when a paused reply is sent again to
                continue. Claude read the message on the call before.

        Returns:
            The Claude reply.
        """
        request_options: dict[str, object] = {}
        if tools:
            request_options["tools"] = tools
            if tool_choice is not None:
                request_options["tool_choice"] = tool_choice
        system_for_request: str | list[dict[str, object]] = system
        messages_for_request = messages_for_this_call
        if cache_prompt:
            system_for_request = build_system_blocks_with_cache_breakpoint(
                system=system
            )
            messages_for_request = build_messages_with_cache_breakpoint(
                messages=messages_for_this_call
            )
        last_turn_is_a_user_turn = (
            len(messages_for_request) > 0 and messages_for_request[-1]["role"] == "user"
        )
        if trailing_system_message is not None and last_turn_is_a_user_turn:
            messages_for_request = [
                *messages_for_request,
                {"role": "system", "content": trailing_system_message},
            ]
        return claude_client.messages.create(
            model=model_id,
            max_tokens=max_tokens,
            output_config={"effort": effort},
            system=system_for_request,
            messages=messages_for_request,
            **request_options,
        )

    def _settings_for_call(self) -> AgentSettingsService:
        """Return AWS settings, reading them from the environment on first use.

        Reading them here, not in `__init__`, means constructing the service
        at process start does not require a Bedrock token. A get or an
        approve never reaches this method.

        Returns:
            The settings used to mint the Bedrock token and choose the model.
        """
        if self._settings is None:
            self._settings = AgentSettingsService.load_from_env()
        return self._settings

    def _model_id_for_call(self) -> str:
        """Return the model id for `messages.create`.

        Tests pass `model_id` so a scripted client does not read the
        environment. The live app leaves it empty and takes
        `agent_model_id` from settings on the first call.

        Returns:
            The model id sent on this call.
        """
        if self._model_id is not None:
            return self._model_id
        return self._settings_for_call().agent_model_id

    def _anthropic_client(self) -> Anthropic:
        """Return the client for one `messages.create`.

        A factory is used when tests supplied one. Otherwise `build` mints
        a Bedrock token, and the client is reused for
        `CLIENT_REFRESH_SECONDS` so each call does not mint another. Building
        it here, not in `__init__`, keeps a read-only process from contacting
        AWS.

        Returns:
            The client that sends this call.
        """
        if self._claude_client_factory is not None:
            return self._claude_client_factory()
        with self._client_lock:
            client_is_fresh = (
                time.monotonic() - self._cached_client_built_at < CLIENT_REFRESH_SECONDS
            )
            if self._cached_client is None or not client_is_fresh:
                self._cached_client = self.build()
                self._cached_client_built_at = time.monotonic()
            return self._cached_client

    def _assistant_content_blocks(
        self, *, model_response: Message
    ) -> list[dict[str, object]]:
        """Serialize the assistant reply so the next call can replay it.

        The next request must include this reply, including any `tool_use`
        block, or the API rejects a following `tool_result` as orphaned.
        `exclude_none=True` drops empty optional fields the API would not
        accept back.

        Args:
            model_response: The Claude reply just received.

        Returns:
            The content blocks to store and replay.
        """
        return [
            content_block.model_dump(exclude_none=True)
            for content_block in model_response.content
        ]
