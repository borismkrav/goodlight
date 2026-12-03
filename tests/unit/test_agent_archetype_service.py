"""Checks how `AgentArchetypeService` saves a person's personality and agent name and writes a preview reply.

The fake database answers the personality stored functions and has no
`insert_message`, so a preview that tried to store a turn would fail the
test. The Claude client is scripted, so no model is called.
"""

from datetime import UTC, datetime
from typing import cast
from uuid import UUID

import pytest
from anthropic import Anthropic
from anthropic.types import Message, TextBlock, Usage

from backend.agent.agent_service import AgentService
from backend.bin.db_service import DbService
from backend.schemas.agent_archetype_models import AgentArchetype, PersonAgentArchetype
from backend.schemas.gear_models import Person
from backend.user.agent_archetype_service import (
    MARKDOWN_REPLY_FORMAT_INSTRUCTION,
    AgentArchetypeNotFound,
    AgentArchetypeService,
    PreviewReplyMissing,
    build_agent_voice_instruction,
)
from backend.user.user_service import PersonNotFound
from tests.unit.agent_archetype_service_fake import (
    TEST_VOICE_PROMPT,
    build_agent_archetype,
    build_person_agent_archetype,
)
from tests.unit.stored_function_db_fake import StoredFunctionDbFake
from tests.unit.test_agent_service import ScriptedClaudeClient

KNOWN_PERSON_ID = UUID("00000000-0000-0000-0000-0000000000e1")
UNKNOWN_PERSON_ID = UUID("00000000-0000-0000-0000-0000000000e2")
EMO_TEENAGER = build_agent_archetype(
    agent_archetype_id="emo_teenager",
    agent_archetype_name="Emo Teenager",
)


class AgentArchetypeDb(StoredFunctionDbFake):
    """Stand-in for `DbService` that knows one person and one personality.

    Each method is named after the stored function it fakes, and keeps the
    picks it was asked to save so a test can check whether a save ran.
    """

    def __init__(self) -> None:
        """Start with no saved picks."""
        self.saved_agent_choices: list[dict[str, str]] = []

    def get_agent_archetype(self, *, agent_archetype_id: str) -> AgentArchetype | None:
        """Return the Emo Teenager for its id, or None for any other id."""
        if agent_archetype_id != EMO_TEENAGER.agent_archetype_id:
            return None
        return EMO_TEENAGER

    def get_person_agent_archetype(self, *, person_id: UUID) -> PersonAgentArchetype | None:
        """Return the known person's personality and agent name, or None for an unknown person."""
        if person_id != KNOWN_PERSON_ID:
            return None
        return build_person_agent_archetype()

    def update_person_agent(
        self, *, person_id: UUID, agent_archetype_id: str, agent_name: str
    ) -> Person | None:
        """Keep the pick and name and return the person with them, or None for an unknown person."""
        if person_id != KNOWN_PERSON_ID:
            return None
        self.saved_agent_choices.append(
            {"agent_archetype_id": agent_archetype_id, "agent_name": agent_name}
        )
        return Person.model_validate(
            {
                "person_id": person_id,
                "first_name": "Kai",
                "last_name": "Thorne",
                "preferred_name": "Kai",
                "agent_archetype_id": agent_archetype_id,
                "agent_name": agent_name,
                "agent_archetype_avatar_path": f"/agent-archetypes/{agent_archetype_id}.webp",
                "theme_preference": "system",
                "font_preference": "geist",
                "temperature_unit": "celsius",
                "distance_unit": "kilometers",
                "created_at": datetime(year=2026, month=10, day=1, tzinfo=UTC),
                "updated_at": datetime(year=2026, month=10, day=1, tzinfo=UTC),
            }
        )


def build_text_reply(*, text: str) -> Message:
    """Build a Claude reply with one text block, or an empty block when `text` is blank."""
    return Message(
        id="msg-1",
        content=[TextBlock(text=text, type="text")],
        model="test-model",
        role="assistant",
        stop_reason="end_turn",
        stop_sequence=None,
        type="message",
        usage=Usage(input_tokens=1, output_tokens=1),
    )


def build_service(
    *, scripted_responses: list[Message]
) -> tuple[AgentArchetypeService, AgentArchetypeDb, ScriptedClaudeClient]:
    """Wire the fake database and a scripted Claude client into the service."""
    agent_archetype_db = AgentArchetypeDb()
    scripted_client = ScriptedClaudeClient(scripted_responses=scripted_responses)
    agent_service = AgentService(
        db_service=cast(DbService, agent_archetype_db),
        model_id="test-model",
        claude_client_factory=lambda: cast(Anthropic, scripted_client),
    )
    agent_archetype_service = AgentArchetypeService(
        db_service=cast(DbService, agent_archetype_db),
        agent_service=agent_service,
    )
    return agent_archetype_service, agent_archetype_db, scripted_client


def test_the_voice_instruction_names_the_agent_and_the_personality_and_keeps_the_rules() -> None:
    """The voice sentence gives the agent's name, carries the prompt, and says the voice changes only wording.

    The name comes first so Claude answers "what is your name?" with the
    name shown above its replies. A playful voice must not loosen rules such
    as "never say a change is saved", so the sentence around the voice
    prompt says so every time.
    """
    voice_instruction = build_agent_voice_instruction(
        agent_name="Luna", agent_archetype=EMO_TEENAGER
    )

    assert voice_instruction.startswith("Your name is Luna. Your voice is Emo Teenager. ")
    assert TEST_VOICE_PROMPT in voice_instruction
    assert "keep every fact correct, follow every rule in this prompt" in voice_instruction


def test_the_voice_instruction_limits_replies_to_the_markdown_the_session_draws() -> None:
    """Every prompt that includes the voice sentence also names the markdown a reply may use.

    The session draws bold, italic, lists, links, and tables. Headings, code
    blocks, and images are ruled out, so Claude is not told to write
    something the screen shows badly.
    """
    voice_instruction = build_agent_voice_instruction(
        agent_name="Luna", agent_archetype=EMO_TEENAGER
    )

    assert voice_instruction.endswith(MARKDOWN_REPLY_FORMAT_INSTRUCTION)
    assert "**bold**" in MARKDOWN_REPLY_FORMAT_INSTRUCTION
    assert "table" in MARKDOWN_REPLY_FORMAT_INSTRUCTION
    assert "Do not use headings, code blocks, or images" in MARKDOWN_REPLY_FORMAT_INSTRUCTION


def test_the_voice_prompt_is_left_out_of_the_api_response() -> None:
    """The browser gets the card fields and never the instruction text."""
    serialized_archetype = EMO_TEENAGER.model_dump(mode="json")

    assert "voice_prompt" not in serialized_archetype
    assert serialized_archetype["agent_archetype_name"] == "Emo Teenager"


def test_saving_a_known_personality_and_name_returns_the_person_with_them() -> None:
    """Save stores the picked personality and the agent name together on the person."""
    agent_archetype_service, agent_archetype_db, _ = build_service(scripted_responses=[])

    updated_person = agent_archetype_service.update_person_agent(
        person_id=KNOWN_PERSON_ID, agent_archetype_id="emo_teenager", agent_name="Luna"
    )

    assert agent_archetype_db.saved_agent_choices == [
        {"agent_archetype_id": "emo_teenager", "agent_name": "Luna"}
    ]
    assert updated_person.agent_archetype_id == "emo_teenager"
    assert updated_person.agent_name == "Luna"


def test_saving_an_unknown_personality_is_refused_before_the_update() -> None:
    """An id with no row is reported by name instead of failing on the foreign key."""
    agent_archetype_service, agent_archetype_db, _ = build_service(scripted_responses=[])

    with pytest.raises(AgentArchetypeNotFound):
        agent_archetype_service.update_person_agent(
            person_id=KNOWN_PERSON_ID, agent_archetype_id="pirate_captain", agent_name="Luna"
        )

    assert agent_archetype_db.saved_agent_choices == []


def test_saving_for_an_unknown_person_raises_person_not_found() -> None:
    """The update returns no row for an unknown person, which is a request error."""
    agent_archetype_service, _, _ = build_service(scripted_responses=[])

    with pytest.raises(PersonNotFound):
        agent_archetype_service.update_person_agent(
            person_id=UNKNOWN_PERSON_ID, agent_archetype_id="emo_teenager", agent_name="Luna"
        )


def test_reading_the_personality_of_an_unknown_person_raises_person_not_found() -> None:
    """Every known person has a personality, so no row means the person is unknown."""
    agent_archetype_service, _, _ = build_service(scripted_responses=[])

    with pytest.raises(PersonNotFound):
        agent_archetype_service.get_person_agent_archetype(person_id=UNKNOWN_PERSON_ID)


def test_the_preview_sends_one_message_in_the_chosen_voice_and_name_and_stores_nothing() -> None:
    """The preview is one call with the typed message, the voice, and the name on screen, and no stored turn.

    The fake database has no `insert_message`, so storing a turn would raise.
    """
    agent_archetype_service, _, scripted_client = build_service(
        scripted_responses=[build_text_reply(text="Sigh. Fine, shoot at sunset.")]
    )

    reply_text = agent_archetype_service.write_preview_reply(
        agent_archetype_id="emo_teenager",
        agent_name="Raven",
        user_message="Should we shift the rooftop look to sunset?",
    )

    sent_request = scripted_client.messages.requests[0]
    assert reply_text == "Sigh. Fine, shoot at sunset."
    assert sent_request["messages"] == [
        {"role": "user", "content": "Should we shift the rooftop look to sunset?"}
    ]
    assert "Your name is Raven. Your voice is Emo Teenager." in str(sent_request["system"])
    assert "tools" not in sent_request


def test_the_preview_of_an_unknown_personality_does_not_call_claude() -> None:
    """An unknown id is refused before any model call, so it costs nothing."""
    agent_archetype_service, _, scripted_client = build_service(scripted_responses=[])

    with pytest.raises(AgentArchetypeNotFound):
        agent_archetype_service.write_preview_reply(
            agent_archetype_id="pirate_captain", agent_name="Luna", user_message="hello"
        )

    assert scripted_client.messages.requests == []


def test_a_preview_reply_with_no_text_raises_instead_of_inventing_one() -> None:
    """A blank reply is an error, so the page never shows a sentence Claude did not write."""
    agent_archetype_service, _, _ = build_service(
        scripted_responses=[build_text_reply(text="   ")]
    )

    with pytest.raises(PreviewReplyMissing):
        agent_archetype_service.write_preview_reply(
            agent_archetype_id="emo_teenager", agent_name="Luna", user_message="hello"
        )
