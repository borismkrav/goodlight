"""Checks that `ShootScheduleService.extract_schedule` turns one sentence into `ShootSchedule`.

The fake Claude client returns scripted tool calls, so these tests open no
network. `ShootScheduleService.collect_shoot_schedule` calls this method for each
message that still needs schedule: the sentence stays in the user's words, and
later code reads the fields. Extraction goes
through `AgentService.send`, so each reply is an assistant turn with
token counts and the Bedrock model id from that call.
"""

from datetime import datetime, time, timedelta, timezone
from typing import cast
from uuid import UUID

import pytest
from anthropic import Anthropic
from anthropic.types import Message, TextBlock, ToolUseBlock, Usage
from pydantic import ValidationError

from backend.agent.agent_service import AgentSession, AgentService
from backend.bin.db_service import DbService
from backend.place.place_resolution_service import PlaceResolutionService
from backend.plan.shoot_schedule_service import (
    MAX_QUESTION_ATTEMPTS,
    QUESTION_NOT_WRITTEN_MESSAGE,
    ShootScheduleService,
)
from backend.schemas.models import ClientClock, RelativeDay, ResolvedPlace, ShootSchedule
from backend.user.agent_archetype_service import AgentArchetypeService
from tests.unit.agent_archetype_service_fake import (
    TEST_VOICE_PROMPT,
    FakeAgentArchetypeService,
)
from tests.unit.plan_service_support import (
    SESSION_ID,
    FIXED_NOW,
    PERSON_ID,
    RESOLVED_TOMORROW,
    RecordingPlaceResolution,
    build_stored_plan,
)
from tests.unit.stored_function_db_fake import StoredFunctionDbFake


class ScriptedMessages:
    """Stand-in for `client.messages` that returns one scripted reply per call."""

    def __init__(self, *, scripted_responses: list[Message]) -> None:
        """Keep the replies in the order `extract_schedule` should receive them."""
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
    """Stand-in for `DbService` that keeps the rows `send` writes."""

    def __init__(self) -> None:
        """Start with no recorded writes."""
        self.recorded_messages: list[dict[str, object]] = []

    def insert_message(
        self,
        *,
        session_id: UUID,
        message_role: str,
        content: str | list[dict[str, object]],
        input_tokens: int | None,
        output_tokens: int | None,
        cache_creation_input_tokens: int | None,
        cache_read_input_tokens: int | None,
        agent_model_id: str | None,
        is_visible_to_user: bool,
        message_kind: str,
        message_payload: dict[str, object] | None,
        created_at: datetime,
    ) -> None:
        """Keep one turn so the test can see that extraction stored the call.

        `message_id` counts the stored turns from 1, the way the identity
        column of `planner.message` does.
        """
        del created_at, message_kind, message_payload
        del cache_creation_input_tokens, cache_read_input_tokens
        self.recorded_messages.append(
            {
                "session_id": session_id,
                "message_id": len(self.recorded_messages) + 1,
                "message_role": message_role,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "agent_model_id": agent_model_id,
                "is_visible_to_user": is_visible_to_user,
            }
        )


def build_message(*, content: list[ToolUseBlock | TextBlock]) -> Message:
    """Build a Claude reply whose content is the tool call under test."""
    return Message(
        id="msg-1",
        content=content,
        model="test-model",
        role="assistant",
        stop_reason="tool_use",
        stop_sequence=None,
        type="message",
        usage=Usage(input_tokens=1, output_tokens=1),
    )


def test_extract_tells_claude_the_visitors_current_date_and_timezone() -> None:
    """The extraction prompt ends with the browser's date, weekday, offset, and timezone.

    Claude has no clock. Without these lines "Christmas" or "Saturday"
    could not become a calendar date.
    """
    scripted_client = ScriptedClaudeClient(
        scripted_responses=[
            build_message(
                content=[
                    ToolUseBlock(
                        id="tool-1",
                        name="submit_shoot_schedule",
                        input={"shoot_date": "2026-12-25"},
                        type="tool_use",
                    )
                ]
            )
        ]
    )
    agent_service = AgentService(
        db_service=cast(DbService, RecordingDb()),
        model_id="test-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    service = ShootScheduleService(
        agent_service=agent_service,
        place_resolution_service=cast(PlaceResolutionService, object()),
        agent_archetype_service=cast(AgentArchetypeService, FakeAgentArchetypeService()),
    )
    new_york_clock = ClientClock(
        local_time=datetime(
            year=2026,
            month=10,
            day=11,
            hour=9,
            minute=30,
            tzinfo=timezone(offset=timedelta(hours=-4)),
        ),
        timezone_name="America/New_York",
    )

    extracted = service.extract_schedule(
        session=AgentSession(session_id=SESSION_ID),
        user_request="Portraits in Miami on Christmas",
        client_clock=new_york_clock,
    )

    sent_system_prompt = scripted_client.messages.requests[0]["system"]
    assert (
        "The current date and time is Sunday 2026-10-11 09:30 "
        "(UTC offset -0400, America/New_York)."
    ) in sent_system_prompt
    assert extracted.shoot_schedule.shoot_date is not None
    assert extracted.shoot_schedule.shoot_date.isoformat() == "2026-12-25"


def _service_scripted_with(*, tool_input: dict[str, str]) -> tuple[ShootScheduleService, ScriptedClaudeClient]:
    """Build a schedule service whose Claude client answers with one tool call.

    Args:
        tool_input: The arguments of the scripted `submit_shoot_schedule` call.

    Returns:
        The service and the scripted client, which keeps the requests it got.
    """
    scripted_client = ScriptedClaudeClient(
        scripted_responses=[
            build_message(
                content=[
                    ToolUseBlock(
                        id="tool-1",
                        name="submit_shoot_schedule",
                        input=tool_input,
                        type="tool_use",
                    )
                ]
            )
        ]
    )
    agent_service = AgentService(
        db_service=cast(DbService, RecordingDb()),
        model_id="test-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    service = ShootScheduleService(
        agent_service=agent_service,
        place_resolution_service=cast(PlaceResolutionService, object()),
        agent_archetype_service=cast(AgentArchetypeService, FakeAgentArchetypeService()),
    )
    return service, scripted_client


def test_extract_does_not_store_the_request_again_when_the_session_already_ends_with_it() -> None:
    """A plan started from a general session has the person's words stored before it exists.

    `user_request=None` means the session already ends with them (and with the
    answer to the `create_plan` tool call). Appending the sentence again would
    store the request twice and put two user turns in a row.
    """
    service, scripted_client = _service_scripted_with(tool_input={"subject": "portraits"})
    session = AgentSession(session_id=SESSION_ID)
    session.messages.append({"role": "user", "content": "Portraits in Paris"})

    extracted = service.extract_schedule(session=session, user_request=None)

    assert extracted.shoot_schedule.subject == "portraits"
    sent_messages = scripted_client.messages.requests[0]["messages"]
    assert sent_messages == [{"role": "user", "content": "Portraits in Paris"}]


def test_a_recorded_schedule_is_stated_in_the_prompt_for_a_relative_change() -> None:
    """The recorded times reach Claude, so "an hour later" can be computed from them.

    Without them Claude would have to dig the times out of the session history,
    where a time given over two messages is split across turns.
    """
    service, scripted_client = _service_scripted_with(
        tool_input={"window_start_local": "17:00:00", "window_end_local": "19:00:00"}
    )
    recorded_schedule = ShootSchedule(
        subject="architecture",
        window_start_local=time(hour=16),
        window_end_local=time(hour=18),
    )

    extracted = service.extract_schedule(
        session=AgentSession(session_id=SESSION_ID),
        user_request="move it an hour later",
        recorded_schedule=recorded_schedule,
    )

    sent_system_prompt = scripted_client.messages.requests[0]["system"]
    assert "The shoot schedule recorded so far is" in sent_system_prompt
    assert '"window_start_local":"16:00:00"' in sent_system_prompt
    assert '"window_end_local":"18:00:00"' in sent_system_prompt
    assert "Send only the fields the sentence changes or adds." in sent_system_prompt
    assert extracted.shoot_schedule.window_start_local == time(hour=17)
    assert extracted.shoot_schedule.subject is None


def test_nothing_recorded_adds_no_recorded_schedule_to_the_prompt() -> None:
    """The first message, or an empty schedule, has nothing to state."""
    for recorded_schedule in (None, ShootSchedule()):
        service, scripted_client = _service_scripted_with(
            tool_input={"subject": "architecture"}
        )

        service.extract_schedule(
            session=AgentSession(session_id=SESSION_ID),
            user_request="architecture",
            recorded_schedule=recorded_schedule,
        )

        sent_system_prompt = scripted_client.messages.requests[0]["system"]
        assert "recorded so far" not in sent_system_prompt


def test_client_clock_rejects_a_time_without_a_utc_offset() -> None:
    """A naive time is refused, because its date could be a day off."""
    with pytest.raises(ValidationError):
        ClientClock(
            local_time=datetime(year=2026, month=10, day=11, hour=9, minute=30),
            timezone_name="America/New_York",
        )


def test_extract_returns_only_the_facts_the_tool_call_filled() -> None:
    """A `submit_shoot_schedule` call becomes a `ShootSchedule` with the other fields empty.

    The sentence named a subject, a city, and "tomorrow". The service must
    not invent a clock time or a calendar date from that word.
    """
    scripted_client = ScriptedClaudeClient(
        scripted_responses=[
            build_message(
                content=[
                    ToolUseBlock(
                        id="tool-1",
                        name="submit_shoot_schedule",
                        input={
                            "subject": "architecture",
                            "locality": "Lisbon",
                            "relative_day": {"offset_days": 1},
                        },
                        type="tool_use",
                    )
                ]
            )
        ]
    )
    recording_db = RecordingDb()
    agent_service = AgentService(
        db_service=cast(DbService, recording_db),
        model_id="test-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    service = ShootScheduleService(
        agent_service=agent_service,
        place_resolution_service=cast(PlaceResolutionService, object()),
        agent_archetype_service=cast(AgentArchetypeService, FakeAgentArchetypeService()),
    )
    session = AgentSession(session_id=SESSION_ID)

    extracted = service.extract_schedule(
        session=session,
        user_request="Architecture in Lisbon tomorrow",
    )

    assert extracted.shoot_schedule == ShootSchedule(
        subject="architecture",
        locality="Lisbon",
        relative_day=RelativeDay(offset_days=1),
    )
    sent_request = scripted_client.messages.requests[0]
    assert sent_request["messages"] == [
        {"role": "user", "content": "Architecture in Lisbon tomorrow"}
    ]
    assert sent_request["tool_choice"] == {
        "type": "auto",
        "disable_parallel_tool_use": True,
    }
    assert [
        message
        for message in recording_db.recorded_messages
        if message["message_role"] == "assistant"
    ] == [
        {
            "session_id": SESSION_ID,
            "message_id": 2,
            "message_role": "assistant",
            "input_tokens": 1,
            "output_tokens": 1,
            "agent_model_id": "test-model",
            "is_visible_to_user": True,
        }
    ]


def test_extract_retries_once_when_the_tool_arguments_are_invalid() -> None:
    """A bad `relative_day` is sent back once, and the second call is returned.

    The first tool call used a word the schema does not allow. The second
    request must include that error so Claude can replace it. The second
    reply is valid, so the service returns it and makes no third call, and
    both assistant turns are stored with their token counts.
    """
    scripted_client = ScriptedClaudeClient(
        scripted_responses=[
            build_message(
                content=[
                    ToolUseBlock(
                        id="tool-1",
                        name="submit_shoot_schedule",
                        input={"relative_day": "next week"},
                        type="tool_use",
                    )
                ]
            ),
            build_message(
                content=[
                    ToolUseBlock(
                        id="tool-2",
                        name="submit_shoot_schedule",
                        input={"locality": "Lisbon"},
                        type="tool_use",
                    )
                ]
            ),
        ]
    )
    recording_db = RecordingDb()
    agent_service = AgentService(
        db_service=cast(DbService, recording_db),
        model_id="test-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    service = ShootScheduleService(
        agent_service=agent_service,
        place_resolution_service=cast(PlaceResolutionService, object()),
        agent_archetype_service=cast(AgentArchetypeService, FakeAgentArchetypeService()),
    )
    session = AgentSession(session_id=SESSION_ID)

    extracted = service.extract_schedule(
        session=session,
        user_request="Lisbon next week",
    )

    assert extracted.shoot_schedule == ShootSchedule(locality="Lisbon")
    second_request = scripted_client.messages.requests[1]
    second_messages = second_request["messages"]
    assert isinstance(second_messages, list)
    correction = second_messages[-1]
    assert correction["role"] == "user"
    assert correction["content"][0]["is_error"] is True
    assert "relative_day" in correction["content"][0]["content"]
    assert [
        message
        for message in recording_db.recorded_messages
        if message["message_role"] == "assistant"
    ] == [
        {
            "session_id": SESSION_ID,
            "message_id": 2,
            "message_role": "assistant",
            "input_tokens": 1,
            "output_tokens": 1,
            "agent_model_id": "test-model",
            "is_visible_to_user": True,
        },
        {
            "session_id": SESSION_ID,
            "message_id": 4,
            "message_role": "assistant",
            "input_tokens": 1,
            "output_tokens": 1,
            "agent_model_id": "test-model",
            "is_visible_to_user": True,
        },
    ]


def test_extract_returns_the_title_beside_the_schedule() -> None:
    """A requested title is returned next to the schedule, not inside them.

    The first message is still `Untitled` when this runs. The title has to
    come back on `ExtractedShootSchedule` so the plan row can store it.
    Putting it on `ShootSchedule` would write it into the schedule JSON as well.
    """
    scripted_client = ScriptedClaudeClient(
        scripted_responses=[
            build_message(
                content=[
                    ToolUseBlock(
                        id="tool-1",
                        name="submit_shoot_schedule",
                        input={
                            "subject": "portraits",
                            "locality": "Miami",
                            "plan_name": "  Miami portraits  ",
                        },
                        type="tool_use",
                    )
                ]
            )
        ]
    )
    recording_db = RecordingDb()
    agent_service = AgentService(
        db_service=cast(DbService, recording_db),
        model_id="test-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    service = ShootScheduleService(
        agent_service=agent_service,
        place_resolution_service=cast(PlaceResolutionService, object()),
        agent_archetype_service=cast(AgentArchetypeService, FakeAgentArchetypeService()),
    )
    session = AgentSession(session_id=SESSION_ID)

    extracted = service.extract_schedule(
        session=session,
        user_request="Miami portrait photoshoot",
        request_plan_name=True,
    )

    assert extracted.plan_name == "Miami portraits"
    assert extracted.shoot_schedule == ShootSchedule(subject="portraits", locality="Miami")
    assert "plan_name" not in extracted.shoot_schedule.model_dump()
    sent_schema = scripted_client.messages.requests[0]["tools"][0]["input_schema"]
    assert "plan_name" in sent_schema["properties"]


def test_extract_returns_that_the_person_left_the_time_beside_the_schedule() -> None:
    """"You pick the time" comes back as a flag on `ExtractedShootSchedule`, not a schedule field.

    The flag is a fact about one message. Putting it on `ShootSchedule` would
    store it with the plan and make the next message look like it said it too.
    """
    scripted_client = ScriptedClaudeClient(
        scripted_responses=[
            build_message(
                content=[
                    ToolUseBlock(
                        id="tool-1",
                        name="submit_shoot_schedule",
                        input={"person_left_time_to_assistant": True},
                        type="tool_use",
                    )
                ]
            )
        ]
    )
    agent_service = AgentService(
        db_service=cast(DbService, RecordingDb()),
        model_id="test-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    service = ShootScheduleService(
        agent_service=agent_service,
        place_resolution_service=cast(PlaceResolutionService, object()),
        agent_archetype_service=cast(AgentArchetypeService, FakeAgentArchetypeService()),
    )

    extracted = service.extract_schedule(
        session=AgentSession(session_id=SESSION_ID), user_request="you pick, whatever is prettiest"
    )

    assert extracted.person_left_time_to_assistant is True
    assert extracted.shoot_schedule == ShootSchedule()
    sent_schema = scripted_client.messages.requests[0]["tools"][0]["input_schema"]
    assert "person_left_time_to_assistant" in sent_schema["properties"]


def test_collecting_a_reply_that_leaves_the_time_to_the_assistant_tells_the_person_and_finishes() -> None:
    """"You pick" on a plan that only lacks the time ends the collection with no new question.

    The person reads which light was chosen, and the schedule is collected, so
    the confirmation card shows the clock times they can still change.
    """
    scripted_client = ScriptedClaudeClient(
        scripted_responses=[
            build_message(
                content=[
                    ToolUseBlock(
                        id="tool-1",
                        name="submit_shoot_schedule",
                        input={"person_left_time_to_assistant": True},
                        type="tool_use",
                    )
                ]
            )
        ]
    )
    agent_service = AgentService(
        db_service=cast(DbService, RecordingDb()),
        model_id="test-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    service = ShootScheduleService(
        agent_service=agent_service,
        place_resolution_service=cast(PlaceResolutionService, RecordingPlaceResolution()),
        agent_archetype_service=cast(AgentArchetypeService, FakeAgentArchetypeService()),
        clock=lambda: FIXED_NOW,
    )
    session = AgentSession(session_id=SESSION_ID)
    plan_without_a_time = build_stored_plan(
        plan_name="Family portraits in Lisbon",
        shoot_schedule_status="gathering_schedule",
        shoot_schedule=ShootSchedule(
            subject="family portraits",
            locality="Lisbon",
            shoot_date=RESOLVED_TOMORROW,
        ),
        locality_id="city-1",
    )

    collected_plan = service.collect_shoot_schedule(
        plan=plan_without_a_time,
        session=session,
        user_message="you pick, whatever is prettiest",
    )

    assert collected_plan.shoot_schedule_status == "schedule_collected"
    assert collected_plan.follow_up_question is None
    assert collected_plan.shoot_schedule is not None
    assert collected_plan.shoot_schedule.sun_window is not None
    assert collected_plan.shoot_schedule.sun_window.sun_event == "evening_golden_hour"
    visible_assistant_sentences = [
        message["content"]
        for message in session.messages
        if message["role"] == "assistant" and isinstance(message["content"], str)
    ]
    assert any("You left the time to me" in sentence for sentence in visible_assistant_sentences)


def test_the_follow_up_question_speaks_in_the_personality_the_person_picked() -> None:
    """The question is a session reply the person reads, so it uses their personality's voice.

    Without this, a plan's first questions would sound different from every
    other reply in the same session.
    """
    scripted_client = ScriptedClaudeClient(
        scripted_responses=[
            build_message(content=[TextBlock(text="Beep. When should it start?", type="text")])
        ]
    )
    agent_service = AgentService(
        db_service=cast(DbService, RecordingDb()),
        model_id="test-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    fake_agent_archetype_service = FakeAgentArchetypeService()
    service = ShootScheduleService(
        agent_service=agent_service,
        place_resolution_service=cast(PlaceResolutionService, object()),
        agent_archetype_service=cast(AgentArchetypeService, fake_agent_archetype_service),
    )

    question_text = service.ask_for_missing_schedule(
        session=AgentSession(session_id=SESSION_ID), person_id=PERSON_ID
    )

    sent_system_prompt = str(scripted_client.messages.requests[0]["system"])
    assert question_text == "Beep. When should it start?"
    assert fake_agent_archetype_service.requested_person_ids == [PERSON_ID]
    assert TEST_VOICE_PROMPT in sent_system_prompt
    assert "friendly and professional" not in sent_system_prompt


def test_the_follow_up_question_call_states_the_current_date() -> None:
    """The question call is told today's date, so it never says it cannot see the date.

    Without it, a user who answers "this month" is told "I don't have today's
    date", although the extraction call before it was given the date.
    """
    scripted_client = ScriptedClaudeClient(
        scripted_responses=[
            build_message(content=[TextBlock(text="Which Sunday do you mean?", type="text")])
        ]
    )
    agent_service = AgentService(
        db_service=cast(DbService, RecordingDb()),
        model_id="test-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    service = ShootScheduleService(
        agent_service=agent_service,
        place_resolution_service=cast(PlaceResolutionService, object()),
        agent_archetype_service=cast(AgentArchetypeService, FakeAgentArchetypeService()),
    )
    miami_clock = ClientClock(
        local_time=datetime(
            year=2026,
            month=11,
            day=10,
            hour=23,
            minute=9,
            tzinfo=timezone(offset=timedelta(hours=-5)),
        ),
        timezone_name="America/New_York",
    )
    session = AgentSession(session_id=SESSION_ID)
    session.messages.append({"role": "user", "content": "this month"})

    service.ask_for_missing_schedule(session=session, person_id=PERSON_ID, client_clock=miami_clock)

    sent_messages = scripted_client.messages.requests[0]["messages"]
    assert sent_messages[-1]["role"] == "system"
    assert "Tuesday 2026-11-10 23:09" in sent_messages[-1]["content"]


def build_reply_with_no_text() -> Message:
    """Build a Claude reply that has no content blocks, the empty reply seen in the stress test."""
    return Message(
        id="msg-empty",
        content=[],
        model="test-model",
        role="assistant",
        stop_reason="end_turn",
        stop_sequence=None,
        type="message",
        usage=Usage(input_tokens=1, output_tokens=0),
    )


def _service_and_session_for_question(
    *, scripted_responses: list[Message]
) -> tuple[ShootScheduleService, ScriptedClaudeClient, RecordingDb, AgentSession]:
    """Build the service with scripted replies and a session that holds the user's request."""
    scripted_client = ScriptedClaudeClient(scripted_responses=scripted_responses)
    recording_db = RecordingDb()
    agent_service = AgentService(
        db_service=cast(DbService, recording_db),
        model_id="test-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    service = ShootScheduleService(
        agent_service=agent_service,
        place_resolution_service=cast(PlaceResolutionService, object()),
        agent_archetype_service=cast(AgentArchetypeService, FakeAgentArchetypeService()),
    )
    session = AgentSession(session_id=SESSION_ID)
    agent_service.append_message(
        session=session,
        role="user",
        is_visible_to_user=True,
        content="just pick a good time for me",
    )
    return service, scripted_client, recording_db, session


def test_the_follow_up_question_is_asked_again_when_the_first_reply_has_no_text() -> None:
    """One empty reply is retried, so the user still gets Claude's own question.

    The second request must not replay the empty assistant turn, because the
    API rejects an assistant turn with no content.
    """
    service, scripted_client, _, session = _service_and_session_for_question(
        scripted_responses=[
            build_reply_with_no_text(),
            build_message(content=[TextBlock(text="Which day works?", type="text")]),
        ]
    )

    question_text = service.ask_for_missing_schedule(session=session, person_id=PERSON_ID)

    assert question_text == "Which day works?"
    assert len(scripted_client.messages.requests) == 2
    second_request_messages = scripted_client.messages.requests[1]["messages"]
    assert [message["role"] for message in second_request_messages] == ["user", "system"]


def test_the_application_writes_the_question_when_every_reply_has_no_text() -> None:
    """Empty replies on every attempt store a fixed sentence and do not raise.

    Raising would make the plan fail, and the session would become read-only
    after one empty reply. The sentence is the application's own turn, so it
    has no token counts or model id.
    """
    service, scripted_client, recording_db, session = _service_and_session_for_question(
        scripted_responses=[build_reply_with_no_text() for _ in range(MAX_QUESTION_ATTEMPTS)]
    )

    question_text = service.ask_for_missing_schedule(session=session, person_id=PERSON_ID)

    assert question_text == QUESTION_NOT_WRITTEN_MESSAGE
    assert len(scripted_client.messages.requests) == MAX_QUESTION_ATTEMPTS
    assert session.messages[-1] == {"role": "assistant", "content": QUESTION_NOT_WRITTEN_MESSAGE}
    stored_sentence = recording_db.recorded_messages[-1]
    assert stored_sentence["message_role"] == "assistant"
    assert stored_sentence["is_visible_to_user"] is True
    assert stored_sentence["input_tokens"] is None
    assert stored_sentence["agent_model_id"] is None


class CityOnlyPlaceResolution:
    """Stand-in for `PlaceResolutionService` that knows Dayton but no landmark in it."""

    def __init__(self) -> None:
        """Start with no recorded lookups."""
        self.searched_place_names: list[str | None] = []

    def resolve(self, *, place_name: str | None, **area_names: object) -> ResolvedPlace | None:
        """Record the lookup, find nothing for a landmark, and return Dayton for the city alone."""
        del area_names
        self.searched_place_names.append(place_name)
        if place_name is not None:
            return None
        return ResolvedPlace(
            locality_id="dayton",
            locality="Dayton",
            administrative_area_level_1="Ohio",
            country="United States",
            country_code="US",
            latitude=39.76,
            longitude=-84.19,
            timezone_name="America/New_York",
        )


def _service_over(*, place_resolution: CityOnlyPlaceResolution) -> ShootScheduleService:
    """Build the service with the fake place lookup, for the steps that call no model."""
    return ShootScheduleService(
        agent_service=cast(AgentService, object()),
        place_resolution_service=cast(PlaceResolutionService, place_resolution),
        agent_archetype_service=cast(AgentArchetypeService, FakeAgentArchetypeService()),
    )


def _park_in_dayton_request() -> ShootSchedule:
    """The first message of the stress test: a park that is not on the map, in a city that is."""
    return ShootSchedule(
        subject="portraits",
        place_name="Maple Grove Park",
        locality="Dayton",
        shoot_date=datetime(year=2026, month=11, day=7).date(),
        window_start_local=time(hour=16),
        window_end_local=time(hour=18),
    )


def test_a_landmark_that_is_not_found_falls_back_to_its_city_instead_of_asking_again() -> None:
    """Asking for "Maple Grove Park" again cannot help when the map does not have it.

    The first schedule collection goes on with Dayton, drops the landmark from
    the schedule, and reports which landmark was dropped so the person is told.
    """
    place_resolution = CityOnlyPlaceResolution()
    service = _service_over(place_resolution=place_resolution)

    applied_change = service.apply_schedule_change(
        stored_schedule=None,
        stored_locality_id=None,
        stored_poi_id=None,
        extracted_schedule=_park_in_dayton_request(),
        falls_back_to_locality=True,
    )

    assert place_resolution.searched_place_names == ["Maple Grove Park", None]
    assert applied_change.locality_id == "dayton"
    assert applied_change.poi_id is None
    assert applied_change.shoot_schedule.place_name is None
    assert applied_change.unfound_place_name == "Maple Grove Park"
    assert applied_change.named_place_was_not_found is False
    assert applied_change.missing_schedule_groups == []


def test_a_schedule_change_still_reports_a_landmark_that_is_not_found() -> None:
    """A change on a confirmed plan must not drop the landmark without the person knowing."""
    place_resolution = CityOnlyPlaceResolution()
    service = _service_over(place_resolution=place_resolution)

    applied_change = service.apply_schedule_change(
        stored_schedule=None,
        stored_locality_id=None,
        stored_poi_id=None,
        extracted_schedule=_park_in_dayton_request(),
    )

    assert place_resolution.searched_place_names == ["Maple Grove Park"]
    assert applied_change.locality_id is None
    assert applied_change.named_place_was_not_found is True
    assert applied_change.unfound_place_name is None


def test_the_question_after_a_landmark_that_is_not_found_is_asked_after_a_user_turn() -> None:
    """The follow-up question call ends on a user turn even after the "not found" sentence.

    The sentence that tells the person their landmark was dropped is an
    assistant turn the application stores after the `tool_result`. The model
    rejects a request that ends on an assistant turn ("does not support
    assistant message prefill"), so without the hidden user turn that repeats
    the missing groups, every plan whose landmark was not on the map failed
    with a 500 as soon as a group was still empty.
    """
    scripted_client = ScriptedClaudeClient(
        scripted_responses=[
            build_message(
                content=[
                    ToolUseBlock(
                        id="tool-1",
                        name="submit_shoot_schedule",
                        input={
                            "subject": "portraits",
                            "place_name": "Maple Grove Park",
                            "locality": "Dayton",
                            "window_start_local": "16:00:00",
                            "plan_name": "Portraits in Dayton",
                        },
                        type="tool_use",
                    )
                ]
            ),
            build_message(content=[TextBlock(text="When does the shoot end?", type="text")]),
        ]
    )
    agent_service = AgentService(
        db_service=cast(DbService, RecordingDb()),
        model_id="test-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    service = ShootScheduleService(
        agent_service=agent_service,
        place_resolution_service=cast(PlaceResolutionService, CityOnlyPlaceResolution()),
        agent_archetype_service=cast(AgentArchetypeService, FakeAgentArchetypeService()),
        clock=lambda: FIXED_NOW,
    )
    session = AgentSession(session_id=SESSION_ID)

    collected_plan = service.collect_shoot_schedule(
        plan=build_stored_plan(),
        session=session,
        user_message="Portraits at Maple Grove Park in Dayton from 4pm",
    )

    question_request_messages = cast(
        list[dict[str, object]], scripted_client.messages.requests[1]["messages"]
    )
    conversation_turns = [
        message for message in question_request_messages if message["role"] != "system"
    ]
    assert conversation_turns[-1]["role"] == "user"
    assert collected_plan.shoot_schedule_status == "gathering_schedule"
    assert collected_plan.follow_up_question == "When does the shoot end?"
