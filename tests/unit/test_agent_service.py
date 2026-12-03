"""Checks that `AgentService.send` stores every Claude call.

The fake client returns scripted replies, and the fake database service
keeps the rows. These tests open no network and no database. A caller
that called `messages.create` itself would skip the session's message table,
including the token counts on the assistant turn. A plan's session is stored in
`planner.plan_message` and a person's gear session in `planner.gear_message`;
the tests check that each session reaches its own table.
"""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal, cast
from uuid import UUID

import pytest
from anthropic import Anthropic
from anthropic.types import Message, TextBlock, ToolUseBlock, Usage
from pydantic import BaseModel

from backend.agent.agent_service import (
    CUT_OFF_TOOL_CALL_ERROR,
    AgentSession,
    AgentService,
    ToolCallRejected,
    ToolResultBlock,
    build_messages_with_cache_breakpoint,
)
from backend.bin.db_service import DbService
from backend.schemas.models import SessionMessage, MessageKind, StoredMessage, TokenUsage
from tests.unit.stored_function_db_fake import StoredFunctionDbFake

PLAN_SESSION_ID = UUID("00000000-0000-0000-0000-0000000000c1")
GEAR_SESSION_ID = UUID("00000000-0000-0000-0000-0000000000c2")


class ScriptedMessages:
    """Stand-in for `client.messages` that returns one scripted reply per call."""

    def __init__(self, *, scripted_responses: list[Message]) -> None:
        """Keep the replies in the order `send` should receive them."""
        self._scripted_responses = list(scripted_responses)
        self.requests: list[dict[str, object]] = []

    def create(self, **request: object) -> Message:
        """Record the request and return the next scripted reply."""
        self.requests.append(request)
        return self._scripted_responses.pop(0)


class ScriptedClaudeClient:
    """Stand-in for `Anthropic` with only the `messages.create` the service uses."""

    def __init__(self, *, scripted_responses: list[Message]) -> None:
        """Wrap the scripted replies in a `messages` attribute."""
        self.messages = ScriptedMessages(scripted_responses=scripted_responses)


class RecordingDb(StoredFunctionDbFake):
    """Stand-in for `DbService` that keeps the turns `send` writes.

    Every session uses the same stored functions, as it does in Postgres. Each
    turn is kept with the session it was stored under, so a test can check
    which session a turn reached.
    """

    def __init__(self) -> None:
        """Start with no recorded writes."""
        self.recorded_messages: list[dict[str, object]] = []

    def insert_message(self, *, session_id: UUID, **turn: object) -> StoredMessage:
        """Keep one session turn and return its id, as `planner.insert_message` does."""
        return self._record_turn(session_id=session_id, turn=turn)

    def get_messages(
        self, *, session_id: UUID, only_visible_to_user: bool
    ) -> list[SessionMessage]:
        """Return the stored session turns, as `planner.get_messages` would."""
        return self._stored_turns(
            session_id=session_id, only_visible_to_user=only_visible_to_user
        )

    def get_session_token_usage(self, *, session_id: UUID) -> TokenUsage:
        """Add up the tokens of one session, with a flat price for the test."""
        session_turns = self._stored_turns(session_id=session_id, only_visible_to_user=False)
        return TokenUsage(
            input_tokens=sum(turn.input_tokens or 0 for turn in session_turns),
            output_tokens=sum(turn.output_tokens or 0 for turn in session_turns),
            cost_usd=Decimal(0),
        )

    def _record_turn(self, *, session_id: UUID, turn: dict[str, object]) -> StoredMessage:
        """Keep one turn and number it the way the identity column does.

        The id counts every stored turn, across all sessions, because one
        identity column numbers the rows of a table, not of a session.
        """
        message_id = len(self.recorded_messages) + 1
        self.recorded_messages.append(
            {
                "session_id": session_id,
                "message_id": message_id,
                "message_role": turn["message_role"],
                "content": turn["content"],
                "input_tokens": turn["input_tokens"],
                "output_tokens": turn["output_tokens"],
                "cache_creation_input_tokens": turn["cache_creation_input_tokens"],
                "cache_read_input_tokens": turn["cache_read_input_tokens"],
                "agent_model_id": turn["agent_model_id"],
                "is_visible_to_user": turn["is_visible_to_user"],
                "message_kind": turn["message_kind"],
                "message_payload": turn["message_payload"],
            }
        )
        return StoredMessage(message_id=message_id)

    def _stored_turns(
        self, *, session_id: UUID, only_visible_to_user: bool
    ) -> list[SessionMessage]:
        """Return one session's turns in `message_id` order, optionally only the visible ones."""
        return [
            self._as_message(recorded_message=recorded_message)
            for recorded_message in self.recorded_messages
            if recorded_message["session_id"] == session_id
            and (not only_visible_to_user or recorded_message["is_visible_to_user"])
        ]

    def _as_message(self, *, recorded_message: dict[str, object]) -> SessionMessage:
        """Build the row model the stored function would return."""
        return SessionMessage(
            message_id=cast(int, recorded_message["message_id"]),
            message_role=cast(Literal["user", "assistant"], recorded_message["message_role"]),
            content=cast(str | list[dict[str, object]], recorded_message["content"]),
            input_tokens=cast(int | None, recorded_message["input_tokens"]),
            output_tokens=cast(int | None, recorded_message["output_tokens"]),
            agent_model_id=cast(str | None, recorded_message["agent_model_id"]),
            is_visible_to_user=cast(bool, recorded_message["is_visible_to_user"]),
            message_kind=cast(MessageKind, recorded_message["message_kind"]),
            message_payload=cast(dict[str, object] | None, recorded_message["message_payload"]),
            created_at=datetime.now(tz=UTC),
        )


def build_message(
    *,
    text: str,
    input_tokens: int,
    output_tokens: int,
    cache_creation_input_tokens: int | None = None,
    cache_read_input_tokens: int | None = None,
) -> Message:
    """Build a Claude reply with the usage fields the service stores."""
    return Message(
        id="msg-1",
        content=[TextBlock(text=text, type="text")],
        model="response-model",
        role="assistant",
        stop_reason="end_turn",
        stop_sequence=None,
        type="message",
        usage=Usage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_creation_input_tokens=cache_creation_input_tokens,
            cache_read_input_tokens=cache_read_input_tokens,
        ),
    )


def test_send_records_each_claude_response_on_the_plan_session() -> None:
    """Two sends store both turns, and each assistant turn keeps its token counts.

    The second request must replay the first user turn and the first
    assistant reply. The database numbers each stored turn, so the ids
    count 1 through 4. User turns leave the token columns and
    `agent_model_id` empty. Each assistant turn stores the model id
    sent on `messages.create`, and the cache token counts from the response
    (0 when the response reports none).
    """
    recording_db = RecordingDb()
    scripted_client = ScriptedClaudeClient(
        scripted_responses=[
            build_message(
                text="first reply",
                input_tokens=12,
                output_tokens=4,
                cache_creation_input_tokens=3,
                cache_read_input_tokens=8,
            ),
            build_message(text="second reply", input_tokens=20, output_tokens=5),
        ]
    )
    agent_service = AgentService(
        db_service=cast(DbService, recording_db),
        model_id="requested-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    session = AgentSession(session_id=PLAN_SESSION_ID)
    agent_service.append_message(
        session=session,
        role="user",
        is_visible_to_user=True,
        content="Architecture in Lisbon tomorrow",
    )

    first_response = agent_service.send(
        session=session,
        system="Extract the schedule.",
        tools=[{"name": "submit_shoot_schedule"}],
        max_tokens=800,
        effort="low",
        tool_choice={"type": "tool", "name": "submit_shoot_schedule"},
    )
    agent_service.append_message(
        session=session,
        role="user",
        is_visible_to_user=False,
        content="Use a valid relative_day.",
    )
    second_response = agent_service.send(
        session=session,
        system="Extract the schedule.",
        tools=[{"name": "submit_shoot_schedule"}],
        max_tokens=800,
        effort="low",
    )

    assert first_response.content[0].text == "first reply"
    assert second_response.content[0].text == "second reply"
    assert scripted_client.messages.requests[0]["model"] == "requested-model"
    assert scripted_client.messages.requests[0]["messages"] == [
        {"role": "user", "content": "Architecture in Lisbon tomorrow"}
    ]
    assert scripted_client.messages.requests[0]["tool_choice"] == {
        "type": "tool",
        "name": "submit_shoot_schedule",
    }
    assert scripted_client.messages.requests[1]["messages"] == [
        {"role": "user", "content": "Architecture in Lisbon tomorrow"},
        {"role": "assistant", "content": [{"text": "first reply", "type": "text"}]},
        {"role": "user", "content": "Use a valid relative_day."},
    ]
    assert "tool_choice" not in scripted_client.messages.requests[1]
    assert recording_db.recorded_messages == [
        {
            "session_id": PLAN_SESSION_ID,
            "message_id": 1,
            "message_role": "user",
            "content": "Architecture in Lisbon tomorrow",
            "input_tokens": None,
            "output_tokens": None,
            "cache_creation_input_tokens": None,
            "cache_read_input_tokens": None,
            "agent_model_id": None,
            "is_visible_to_user": True,
            "message_kind": "text",
            "message_payload": None,
        },
        {
            "session_id": PLAN_SESSION_ID,
            "message_id": 2,
            "message_role": "assistant",
            "content": [{"text": "first reply", "type": "text"}],
            "input_tokens": 12,
            "output_tokens": 4,
            "cache_creation_input_tokens": 3,
            "cache_read_input_tokens": 8,
            "agent_model_id": "requested-model",
            "is_visible_to_user": True,
            "message_kind": "text",
            "message_payload": None,
        },
        {
            "session_id": PLAN_SESSION_ID,
            "message_id": 3,
            "message_role": "user",
            "content": "Use a valid relative_day.",
            "input_tokens": None,
            "output_tokens": None,
            "cache_creation_input_tokens": None,
            "cache_read_input_tokens": None,
            "agent_model_id": None,
            "is_visible_to_user": False,
            "message_kind": "text",
            "message_payload": None,
        },
        {
            "session_id": PLAN_SESSION_ID,
            "message_id": 4,
            "message_role": "assistant",
            "content": [{"text": "second reply", "type": "text"}],
            "input_tokens": 20,
            "output_tokens": 5,
            "cache_creation_input_tokens": 0,
            "cache_read_input_tokens": 0,
            "agent_model_id": "requested-model",
            "is_visible_to_user": True,
            "message_kind": "text",
            "message_payload": None,
        },
    ]


class FactsInput(BaseModel):
    """A small tool input used to check `send_forced_tool`."""

    subject: str


def build_tool_use_message(*, tool_input: dict[str, object], tool_use_id: str) -> Message:
    """Build a Claude reply that calls the `submit_facts` tool."""
    return Message(
        id="msg-1",
        content=[
            ToolUseBlock(
                id=tool_use_id,
                name="submit_facts",
                input=tool_input,
                type="tool_use",
            )
        ],
        model="response-model",
        role="assistant",
        stop_reason="tool_use",
        stop_sequence=None,
        type="message",
        usage=Usage(input_tokens=10, output_tokens=2),
    )


def _forced_tool_service(
    *, replies: list[Message]
) -> tuple[AgentService, RecordingDb, ScriptedClaudeClient]:
    """Build an agent service whose client returns the scripted replies."""
    recording_db = RecordingDb()
    scripted_client = ScriptedClaudeClient(scripted_responses=replies)
    agent_service = AgentService(
        db_service=cast(DbService, recording_db),
        model_id="requested-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    return agent_service, recording_db, scripted_client


def test_send_leaves_thinking_blocks_out_of_the_request_but_keeps_them_stored() -> None:
    """A replayed thinking block is signed to another prompt, so the request omits it.

    The assistant turn holds a thinking block and a tool call. The request
    for the next call keeps the tool call and drops the thinking block. The
    session list the service keeps still has both blocks.
    """
    scripted_client = ScriptedClaudeClient(
        scripted_responses=[build_message(text="reply", input_tokens=1, output_tokens=1)]
    )
    agent_service = AgentService(
        db_service=cast(DbService, RecordingDb()),
        model_id="requested-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    session = AgentSession(session_id=PLAN_SESSION_ID)
    assistant_blocks = [
        {"type": "thinking", "thinking": "", "signature": "abc"},
        {"type": "tool_use", "id": "toolu_1", "name": "submit", "input": {}},
    ]
    agent_service.append_message(
        session=session, role="user", is_visible_to_user=True, content="hi"
    )
    agent_service.append_message(
        session=session,
        role="assistant",
        is_visible_to_user=True,
        content=assistant_blocks,
    )
    agent_service.append_message(
        session=session,
        role="user",
        is_visible_to_user=False,
        content=[{"type": "tool_result", "tool_use_id": "toolu_1", "content": "ok"}],
    )

    agent_service.send(session=session, system="Ask.", max_tokens=100, effort="low")

    sent_messages = scripted_client.messages.requests[0]["messages"]
    assert sent_messages[1]["content"] == [assistant_blocks[1]]
    assert session.messages[1]["content"] == assistant_blocks


def test_send_leaves_an_assistant_turn_with_no_content_out_of_the_request() -> None:
    """An empty assistant turn stays stored but is not replayed, because the API rejects it.

    Claude can return a reply with no content blocks. Replaying that turn would
    make every later call on the session fail with a 400.
    """
    scripted_client = ScriptedClaudeClient(
        scripted_responses=[build_message(text="reply", input_tokens=1, output_tokens=1)]
    )
    agent_service = AgentService(
        db_service=cast(DbService, RecordingDb()),
        model_id="requested-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    session = AgentSession(session_id=PLAN_SESSION_ID)
    agent_service.append_message(
        session=session, role="user", is_visible_to_user=True, content="hi"
    )
    agent_service.append_message(
        session=session, role="assistant", is_visible_to_user=True, content=[]
    )

    agent_service.send(session=session, system="Ask.", max_tokens=100, effort="low")

    sent_messages = scripted_client.messages.requests[0]["messages"]
    assert [message["role"] for message in sent_messages] == ["user"]
    assert session.messages[1] == {"role": "assistant", "content": []}


def test_send_forced_tool_returns_valid_arguments_without_answering_them() -> None:
    """A valid call is returned with its id, and the caller writes the tool result."""
    agent_service, recording_db, _ = _forced_tool_service(
        replies=[
            build_tool_use_message(tool_input={"subject": "architecture"}, tool_use_id="call-1")
        ]
    )
    session = AgentSession(session_id=PLAN_SESSION_ID)

    submitted, tool_use_id = agent_service.send_forced_tool(
        session=session,
        system="Extract.",
        tool_name="submit_facts",
        tool_description="Submit schedule.",
        input_model=FactsInput,
        max_tokens=100,
        effort="low",
        max_attempts=3,
    )

    assert submitted.subject == "architecture"
    assert tool_use_id == "call-1"
    assert [turn["message_role"] for turn in recording_db.recorded_messages] == ["assistant"]


def test_send_forced_tool_sends_an_error_result_and_asks_again() -> None:
    """Invalid arguments get an error `tool_result` for that call id, then a retry."""
    agent_service, recording_db, scripted_client = _forced_tool_service(
        replies=[
            build_tool_use_message(tool_input={"wrong": 1}, tool_use_id="call-1"),
            build_tool_use_message(tool_input={"subject": "portraits"}, tool_use_id="call-2"),
        ]
    )
    session = AgentSession(session_id=PLAN_SESSION_ID)

    submitted, tool_use_id = agent_service.send_forced_tool(
        session=session,
        system="Extract.",
        tool_name="submit_facts",
        tool_description="Submit schedule.",
        input_model=FactsInput,
        max_tokens=100,
        effort="low",
        max_attempts=3,
    )

    assert (submitted.subject, tool_use_id) == ("portraits", "call-2")
    correction_turn = recording_db.recorded_messages[1]
    assert correction_turn["message_role"] == "user"
    correction_block = cast(list[dict[str, object]], correction_turn["content"])[0]
    assert correction_block["tool_use_id"] == "call-1"
    assert correction_block["is_error"] is True
    assert len(scripted_client.messages.requests) == 2


def test_send_forced_tool_tells_claude_when_its_reply_hit_the_output_limit() -> None:
    """A cut-off call is answered with the output-limit text, not a validation error.

    The first reply is cut off with `{}` arguments, so validating it would say
    that `subject` is missing. The correction must name the output limit.
    """
    cut_off_reply = build_tool_use_message(tool_input={}, tool_use_id="call-1").model_copy(
        update={"stop_reason": "max_tokens"}
    )
    agent_service, recording_db, scripted_client = _forced_tool_service(
        replies=[
            cut_off_reply,
            build_tool_use_message(tool_input={"subject": "portraits"}, tool_use_id="call-2"),
        ]
    )
    session = AgentSession(session_id=PLAN_SESSION_ID)

    submitted, tool_use_id = agent_service.send_forced_tool(
        session=session,
        system="Extract.",
        tool_name="submit_facts",
        tool_description="Submit schedule.",
        input_model=FactsInput,
        max_tokens=100,
        effort="low",
        max_attempts=3,
    )

    assert (submitted.subject, tool_use_id) == ("portraits", "call-2")
    correction_block = cast(
        list[dict[str, object]], recording_db.recorded_messages[1]["content"]
    )[0]
    assert correction_block["tool_use_id"] == "call-1"
    assert correction_block["content"] == CUT_OFF_TOOL_CALL_ERROR
    assert len(scripted_client.messages.requests) == 2


def test_send_forced_tool_raises_after_the_last_attempt() -> None:
    """When every attempt is invalid, the chosen error is raised with the last reason."""

    class SubjectRejected(ToolCallRejected):
        """Stand-in for a step's own rejection error."""

    agent_service, _, scripted_client = _forced_tool_service(
        replies=[
            build_tool_use_message(tool_input={"wrong": 1}, tool_use_id="call-1"),
            build_tool_use_message(tool_input={"wrong": 2}, tool_use_id="call-2"),
        ]
    )
    session = AgentSession(session_id=PLAN_SESSION_ID)

    with pytest.raises(SubjectRejected) as rejection:
        agent_service.send_forced_tool(
            session=session,
            system="Extract.",
            tool_name="submit_facts",
            tool_description="Submit schedule.",
            input_model=FactsInput,
            max_tokens=100,
            effort="low",
            max_attempts=2,
            rejection_error=SubjectRejected,
        )

    assert "subject" in rejection.value.detail
    assert len(scripted_client.messages.requests) == 2


def test_a_turn_is_stored_under_the_session_it_names() -> None:
    """A turn is written through `planner.insert_message` with the session id.

    Every session, whatever it is about, shares one table, so the session id is the
    only thing that says which session a turn belongs to.
    """
    recording_db = RecordingDb()
    agent_service = AgentService(
        db_service=cast(DbService, recording_db), model_id="requested-model"
    )
    session = AgentSession(session_id=GEAR_SESSION_ID)

    agent_service.append_message(
        session=session,
        role="user",
        is_visible_to_user=True,
        content="I own a Sony A7 IV",
    )

    assert [
        turn["session_id"] for turn in recording_db.recorded_messages
    ] == [GEAR_SESSION_ID]


def test_reload_session_replays_only_the_named_session() -> None:
    """Reloading a session returns that session's turns, not another session's, as `role` and `content`.

    Two sessions share one table, so a reload must read only the rows of the
    session it names. Billing fields do not go back into the prompt, and
    hidden steering turns do.
    """
    recording_db = RecordingDb()
    agent_service = AgentService(
        db_service=cast(DbService, recording_db), model_id="requested-model"
    )
    plan_session = AgentSession(session_id=PLAN_SESSION_ID)
    gear_session = AgentSession(session_id=GEAR_SESSION_ID)
    agent_service.append_message(
        session=plan_session,
        role="user",
        is_visible_to_user=True,
        content="Architecture in Lisbon",
    )
    agent_service.append_message(
        session=gear_session,
        role="user",
        is_visible_to_user=True,
        content="I own a Sony A7 IV",
    )
    agent_service.append_message(
        session=plan_session,
        role="user",
        is_visible_to_user=False,
        content="Steering turn",
    )

    reloaded_session = agent_service.reload_session(session_id=PLAN_SESSION_ID)

    assert reloaded_session.session_id == PLAN_SESSION_ID
    assert reloaded_session.messages == [
        {"role": "user", "content": "Architecture in Lisbon"},
        {"role": "user", "content": "Steering turn"},
    ]


def test_get_session_token_usage_sums_the_turns_of_the_named_session() -> None:
    """Token usage is read for the session the caller names."""
    recording_db = RecordingDb()
    agent_service = AgentService(
        db_service=cast(DbService, recording_db), model_id="requested-model"
    )
    gear_session = AgentSession(session_id=GEAR_SESSION_ID)
    agent_service.append_message(
        session=gear_session,
        role="assistant",
        is_visible_to_user=True,
        content="Saved.",
        input_tokens=100,
        output_tokens=20,
        agent_model_id="requested-model",
    )

    gear_usage = agent_service.get_session_token_usage(session_id=GEAR_SESSION_ID)
    plan_usage = agent_service.get_session_token_usage(session_id=PLAN_SESSION_ID)

    assert (gear_usage.input_tokens, gear_usage.output_tokens) == (100, 20)
    assert (plan_usage.input_tokens, plan_usage.output_tokens) == (0, 0)


def _agent_service_replying_with(*, scripted_responses: list[Message]) -> tuple[AgentService, RecordingDb]:
    """Build an agent service whose Claude client returns the scripted replies."""
    recording_db = RecordingDb()
    scripted_client = ScriptedClaudeClient(scripted_responses=scripted_responses)
    agent_service = AgentService(
        db_service=cast(DbService, recording_db),
        model_id="requested-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    return agent_service, recording_db


def test_send_stores_a_reply_that_calls_a_tool_as_hidden_when_asked() -> None:
    """The plan session hides the tool call, because the user reads the answer after it.

    The turn is still stored, so the next request replays it and the API accepts
    the `tool_result` that follows. A reply with text only stays visible.
    """
    agent_service, recording_db = _agent_service_replying_with(
        scripted_responses=[
            build_tool_use_message(tool_input={"subject": "x"}, tool_use_id="tool-1"),
            build_message(text="Here you go.", input_tokens=5, output_tokens=2),
        ]
    )
    session = AgentSession(session_id=PLAN_SESSION_ID)

    agent_service.send(
        session=session,
        system="Session.",
        tools=[{"name": "submit_facts"}],
        max_tokens=100,
        effort="low",
        hide_reply_when_it_calls_a_tool=True,
    )
    agent_service.send(
        session=session,
        system="Session.",
        tools=[{"name": "submit_facts"}],
        max_tokens=100,
        effort="low",
        hide_reply_when_it_calls_a_tool=True,
    )

    assert [stored["is_visible_to_user"] for stored in recording_db.recorded_messages] == [
        False,
        True,
    ]


def test_send_keeps_a_reply_that_calls_a_tool_visible_by_default() -> None:
    """Callers that never asked for hiding keep the visible reply they always had."""
    agent_service, recording_db = _agent_service_replying_with(
        scripted_responses=[
            build_tool_use_message(tool_input={"subject": "x"}, tool_use_id="tool-1")
        ]
    )
    session = AgentSession(session_id=PLAN_SESSION_ID)

    agent_service.send(
        session=session,
        system="Extract.",
        tools=[{"name": "submit_facts"}],
        max_tokens=100,
        effort="low",
    )

    assert recording_db.recorded_messages[0]["is_visible_to_user"] is True


def test_append_tool_results_stores_one_hidden_turn_with_every_result() -> None:
    """All the results for one assistant turn go in the single user turn that follows it.

    A failed tool call is marked `is_error`, so Claude reads the text as a
    reason and not as data. A successful one has no `is_error` key.
    """
    agent_service, recording_db = _agent_service_replying_with(scripted_responses=[])
    session = AgentSession(session_id=PLAN_SESSION_ID)

    agent_service.append_tool_results(
        session=session,
        tool_results=[
            ToolResultBlock(tool_use_id="tool-1", text="ok"),
            ToolResultBlock(tool_use_id="tool-2", text="refused", is_error=True),
        ],
    )

    expected_content = [
        {"type": "tool_result", "tool_use_id": "tool-1", "content": "ok"},
        {
            "type": "tool_result",
            "tool_use_id": "tool-2",
            "content": "refused",
            "is_error": True,
        },
    ]
    assert recording_db.recorded_messages[0]["content"] == expected_content
    assert recording_db.recorded_messages[0]["message_role"] == "user"
    assert recording_db.recorded_messages[0]["is_visible_to_user"] is False
    assert session.messages == [{"role": "user", "content": expected_content}]


def test_send_does_not_mark_the_prompt_for_caching_by_default() -> None:
    """A one-shot call sends the plain system string and turns, with no cache marker.

    A single call writes the cache and never reads it, and a cache write costs
    more than a normal input token, so only a tool loop asks for caching.
    """
    scripted_client = ScriptedClaudeClient(
        scripted_responses=[build_message(text="reply", input_tokens=1, output_tokens=1)]
    )
    agent_service = AgentService(
        db_service=cast(DbService, RecordingDb()),
        model_id="requested-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    session = AgentSession(session_id=PLAN_SESSION_ID)
    agent_service.append_message(
        session=session, role="user", is_visible_to_user=True, content="Hello"
    )

    agent_service.send(session=session, system="Be brief.", max_tokens=100, effort="low")

    request = scripted_client.messages.requests[0]
    assert request["system"] == "Be brief."
    assert request["messages"] == [{"role": "user", "content": "Hello"}]


def test_send_passes_the_callers_effort_as_output_config() -> None:
    """The effort a step chooses reaches the request as `output_config.effort`.

    The model thinks on every call, and the thinking shares the output cap with
    the reply. A step that forgot to send its effort ran at the model's default,
    and the schedule step's small cap filled with thinking before the tool call.
    """
    scripted_client = ScriptedClaudeClient(
        scripted_responses=[build_message(text="reply", input_tokens=1, output_tokens=1)]
    )
    agent_service = AgentService(
        db_service=cast(DbService, RecordingDb()),
        model_id="requested-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    session = AgentSession(session_id=PLAN_SESSION_ID)
    agent_service.append_message(
        session=session, role="user", is_visible_to_user=True, content="Hello"
    )

    agent_service.send(session=session, system="Be brief.", max_tokens=100, effort="low")

    request = scripted_client.messages.requests[0]
    assert request["output_config"] == {"effort": "low"}


def test_send_with_caching_marks_the_system_prompt_and_the_newest_turn() -> None:
    """Prompt caching puts one marker on the system block and one on the last turn.

    The system marker also caches the tools, because Claude renders the tools
    before the system prompt. The session's own message list must stay unmarked,
    so the marker never gets stored or replayed from a stale position.
    """
    scripted_client = ScriptedClaudeClient(
        scripted_responses=[build_message(text="reply", input_tokens=1, output_tokens=1)]
    )
    agent_service = AgentService(
        db_service=cast(DbService, RecordingDb()),
        model_id="requested-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    session = AgentSession(session_id=PLAN_SESSION_ID)
    agent_service.append_message(
        session=session, role="user", is_visible_to_user=True, content="Hello"
    )

    agent_service.send(
        session=session,
        system="Be brief.",
        tools=[{"name": "get_plan"}],
        max_tokens=100,
        effort="low",
        cache_prompt=True,
    )

    marker = {"type": "ephemeral"}
    request = scripted_client.messages.requests[0]
    assert request["system"] == [{"type": "text", "text": "Be brief.", "cache_control": marker}]
    assert request["messages"] == [
        {"role": "user", "content": [{"type": "text", "text": "Hello", "cache_control": marker}]}
    ]
    assert session.messages[0] == {"role": "user", "content": "Hello"}


def test_the_cache_marker_goes_on_the_last_block_of_the_last_turn_only() -> None:
    """A tool-result turn keeps its other blocks as they are and marks only the final block."""
    tool_results_turn = {
        "role": "user",
        "content": [
            {"type": "tool_result", "tool_use_id": "tool-1", "content": "one"},
            {"type": "tool_result", "tool_use_id": "tool-2", "content": "two"},
        ],
    }
    earlier_turns: list[dict[str, object]] = [
        {"role": "user", "content": "Plan my shoot"},
        {"role": "assistant", "content": [{"type": "text", "text": "Working on it"}]},
    ]

    marked_turns = build_messages_with_cache_breakpoint(
        messages=[*earlier_turns, tool_results_turn]
    )

    assert marked_turns[:2] == earlier_turns
    assert marked_turns[2]["content"] == [
        {"type": "tool_result", "tool_use_id": "tool-1", "content": "one"},
        {
            "type": "tool_result",
            "tool_use_id": "tool-2",
            "content": "two",
            "cache_control": {"type": "ephemeral"},
        },
    ]
    assert "cache_control" not in tool_results_turn["content"][1]


def test_a_trailing_system_message_goes_after_the_cache_marker_and_is_not_stored() -> None:
    """The note is the last entry of the request, so it cannot change the cached prefix.

    The cache marker stays on the last real turn. The note is only in the
    request: the session's own list and the stored turns do not hold it.
    """
    scripted_client = ScriptedClaudeClient(
        scripted_responses=[build_message(text="reply", input_tokens=1, output_tokens=1)]
    )
    recording_db = RecordingDb()
    agent_service = AgentService(
        db_service=cast(DbService, recording_db),
        model_id="requested-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    session = AgentSession(session_id=PLAN_SESSION_ID)
    agent_service.append_message(
        session=session, role="user", is_visible_to_user=True, content="Hello"
    )

    agent_service.send(
        session=session,
        system="Be brief.",
        max_tokens=100,
        effort="low",
        cache_prompt=True,
        trailing_system_message="The current date and time is Friday 09:15.",
    )

    marker = {"type": "ephemeral"}
    assert scripted_client.messages.requests[0]["messages"] == [
        {"role": "user", "content": [{"type": "text", "text": "Hello", "cache_control": marker}]},
        {"role": "system", "content": "The current date and time is Friday 09:15."},
    ]
    assert [message["role"] for message in session.messages] == ["user", "assistant"]
    assert "Friday 09:15" not in str(recording_db.recorded_messages)


def test_a_trailing_system_message_is_left_out_after_an_assistant_turn() -> None:
    """The API takes a system message only after a user turn, so a resumed reply sends none."""
    scripted_client = ScriptedClaudeClient(
        scripted_responses=[build_message(text="reply", input_tokens=1, output_tokens=1)]
    )
    agent_service = AgentService(
        db_service=cast(DbService, RecordingDb()),
        model_id="requested-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    session = AgentSession(session_id=PLAN_SESSION_ID)
    agent_service.append_message(
        session=session, role="user", is_visible_to_user=True, content="Hello"
    )
    agent_service.append_message(
        session=session,
        role="assistant",
        is_visible_to_user=True,
        content=[{"type": "text", "text": "Working on it"}],
    )

    agent_service.send(
        session=session,
        system="Be brief.",
        max_tokens=100,
        effort="low",
        trailing_system_message="The current date and time is Friday 09:15.",
    )

    roles = [message["role"] for message in scripted_client.messages.requests[0]["messages"]]
    assert roles == ["user", "assistant"]
