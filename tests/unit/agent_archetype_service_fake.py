"""An `AgentArchetypeService` stand-in for the session and schedule tests.

`SessionService` and `ShootScheduleService` read the personality a person picked
and the name they gave the assistant, so the system prompt carries both. The
fake returns one fixed personality and name and records which person was
asked about, so those tests check the prompt without a database.
"""

from uuid import UUID

from backend.schemas.agent_archetype_models import AgentArchetype, PersonAgentArchetype

TEST_VOICE_PROMPT = "Talk like a test voice that says beep before every answer."
TEST_AGENT_NAME = "Luna"


def build_agent_archetype(
    *,
    agent_archetype_id: str = "production_assistant",
    agent_archetype_name: str = "Production Assistant",
    voice_prompt: str = TEST_VOICE_PROMPT,
) -> AgentArchetype:
    """Build one personality as `planner.agent_archetype` would return it."""
    return AgentArchetype(
        agent_archetype_id=agent_archetype_id,
        agent_archetype_name=agent_archetype_name,
        tagline="Call Sheet Commander",
        description="Permits cleared, light meters calibrated, strict logistics pacing.",
        traits=["Organized", "Rigorous", "Timely"],
        sample_quote="Call time is 05:30 sharp.",
        avatar_path=f"/agent-archetypes/{agent_archetype_id}.webp",
        voice_prompt=voice_prompt,
        sort_order=1,
    )


def build_person_agent_archetype() -> PersonAgentArchetype:
    """Build the default personality named `TEST_AGENT_NAME`, as `planner.get_person_agent_archetype` returns it.

    `model_dump` leaves out `voice_prompt`, because that field is marked
    `exclude=True`, so it is passed again by name.
    """
    agent_archetype = build_agent_archetype()
    return PersonAgentArchetype(
        **agent_archetype.model_dump(),
        voice_prompt=agent_archetype.voice_prompt,
        agent_name=TEST_AGENT_NAME,
    )


class FakeAgentArchetypeService:
    """Returns one personality and agent name for every person and records who was asked about."""

    def __init__(self) -> None:
        """Keep the Production Assistant named `TEST_AGENT_NAME` that every lookup returns."""
        self.person_agent_archetype = build_person_agent_archetype()
        self.requested_person_ids: list[UUID] = []

    def get_person_agent_archetype(self, *, person_id: UUID) -> PersonAgentArchetype:
        """Record the person and return the fixed personality and name."""
        self.requested_person_ids.append(person_id)
        return self.person_agent_archetype
