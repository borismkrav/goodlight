"""Own the session assistant's personalities and names: the list, each person's pick, the voice in prompts, and the preview.

A personality (an "agent archetype") is a row of `planner.agent_archetype`.
The agent name is what the person calls the assistant, stored on
`planner.person`. `AgentArchetypeService` lists the personalities for the
Agent settings page, saves the personality and name a person chose, reads
them back so the session and the schedule questions can speak in that voice
under that name, and writes a preview reply in a chosen voice. It is the
only code that calls `planner.list_agent_archetype`,
`planner.get_agent_archetype`, `planner.get_person_agent_archetype`, and
`planner.update_person_agent`, so every rule about personalities and agent
names lives in one class.

`build_agent_voice_instruction` turns a name and a personality into the
instruction every system prompt that writes a reply the person reads
includes. The instruction also says which markdown the replies may use, which
is the markdown the frontend's `MarkdownText` component draws. Keeping that
wording in one function means the session, the schedule questions, and the
preview cannot describe the same agent, or the same reply format, in
different ways.
"""

from uuid import UUID

from backend.agent.agent_service import (
    AgentService,
    ReplyEffort,
    extract_agent_text_from,
)
from backend.bin.db_service import DbService
from backend.schemas.agent_archetype_models import AgentArchetype, PersonAgentArchetype
from backend.schemas.gear_models import Person
from backend.user.user_service import PersonNotFound

# The cap holds the model's thinking as well as the short reply.
MAX_PREVIEW_REPLY_OUTPUT_TOKENS = 3000
# A preview is a few sentences in a voice, so a short think is enough and the
# person sees the reply sooner.
PREVIEW_REPLY_EFFORT: ReplyEffort = "low"

# The markdown a reply may use. The session screen draws bold, italic, lists,
# links, and tables, so the instruction names exactly those. Headings, code
# blocks, and images are ruled out because a session bubble has no good place for
# them, and a short answer reads best as plain sentences.
MARKDOWN_REPLY_FORMAT_INSTRUCTION = (
    "Write replies in markdown that a session bubble can show: **bold** for names of gear, "
    "places, and times, *italic* for light emphasis, a `-` list for three or more items, "
    "and a table when you compare items across the same attributes. "
    "Do not use headings, code blocks, or images, and write a short answer as plain sentences."
)

PREVIEW_REPLY_SYSTEM_PROMPT = """A photographer is trying out how you sound before choosing you.
{agent_voice_instruction}
Reply to their message in two to three sentences with advice a photographer can use. Keep it short, this is just conversation tone preview.
You cannot look anything up, so do not state a forecast, a sun time, or details of a place as fact."""


class AgentArchetypeNotFound(Exception):
    """Raised when `planner.agent_archetype` has no row for the requested id."""


class PreviewReplyMissing(Exception):
    """Raised when Claude's preview reply has no text to show."""


def build_agent_voice_instruction(*, agent_name: str, agent_archetype: AgentArchetype) -> str:
    """Build the instruction that tells Claude its name, its voice, and how to format a reply.

    The name comes first, so when the person asks "what is your name?"
    Claude answers with the name shown above its replies, not the
    personality's name. The personality's `voice_prompt` says how to sound.
    The sentences around it say that the voice changes only the wording,
    because a system prompt also holds rules such as "never say a change is
    saved", and a playful voice must not loosen them. The last sentence is
    `MARKDOWN_REPLY_FORMAT_INSTRUCTION`, so every reply uses only the markdown
    the session screen draws. Every prompt that writes a reply the person reads
    includes this text, so all of them describe the agent and the reply
    format the same way.

    Args:
        agent_name: The name the person gave the assistant, such as "Luna".
        agent_archetype: The personality the person picked.

    Returns:
        The instruction to put into a system prompt.
    """
    return (
        f"Your name is {agent_name}. "
        f"Your voice is {agent_archetype.agent_archetype_name}. "
        f"{agent_archetype.voice_prompt} "
        "The voice changes only how you word a reply: keep every fact correct, "
        "follow every rule in this prompt, and keep replies short. "
        f"{MARKDOWN_REPLY_FORMAT_INSTRUCTION}"
    )


class AgentArchetypeService:
    """List personalities, save and read each person's pick and agent name, and write a preview reply.

    The database and the Claude caller are passed in so a test can replace
    them.
    """

    def __init__(self, *, db_service: DbService, agent_service: AgentService) -> None:
        """Keep the database and the Claude caller.

        Args:
            db_service: Runs the personality stored functions.
            agent_service: Sends the preview reply call to Claude.
        """
        self._db_service = db_service
        self._agent_service = agent_service

    def list_agent_archetypes(self) -> list[AgentArchetype]:
        """Return every personality in the order the Agent settings page shows them."""
        return self._db_service.call_sp_many(
            sp_name="planner.list_agent_archetype",
            parameters={},
            row_model=AgentArchetype,
        )

    def get_agent_archetype(self, *, agent_archetype_id: str) -> AgentArchetype:
        """Return the personality with this id by calling `planner.get_agent_archetype`.

        The id comes from the browser, so an id that matches no row is a
        request error, not an empty result.

        Args:
            agent_archetype_id: The key of the personality, such as `emo_teenager`.

        Returns:
            The personality.

        Raises:
            AgentArchetypeNotFound: No row has this id.
        """
        agent_archetype = self._db_service.call_sp_one_or_none(
            sp_name="planner.get_agent_archetype",
            parameters={"_agent_archetype_id": agent_archetype_id},
            row_model=AgentArchetype,
        )
        if agent_archetype is None:
            raise AgentArchetypeNotFound
        return agent_archetype

    def get_person_agent_archetype(self, *, person_id: UUID) -> PersonAgentArchetype:
        """Return the personality the person picked and the name they gave the assistant, for a system prompt.

        Every person has both, because `planner.person.agent_archetype_id`
        and `planner.person.agent_name` are never null and start as the
        Production Assistant.

        Args:
            person_id: The person the reply is written for.

        Returns:
            The person's personality with their `agent_name`.

        Raises:
            PersonNotFound: No person has this id.
        """
        person_agent_archetype = self._db_service.call_sp_one_or_none(
            sp_name="planner.get_person_agent_archetype",
            parameters={"_person_id": person_id},
            row_model=PersonAgentArchetype,
        )
        if person_agent_archetype is None:
            raise PersonNotFound
        return person_agent_archetype

    def update_person_agent(
        self, *, person_id: UUID, agent_archetype_id: str, agent_name: str
    ) -> Person:
        """Save the personality and the agent name a person chose on the Agent settings page.

        Both are saved together because the page edits them together:
        picking a card resets the name to that card's name, and Save stores
        the pair. The personality id is checked with `get_agent_archetype`
        first, so an unknown personality is reported by name instead of
        failing on the foreign key as a server error. The route has already
        trimmed the name and checked its length.

        Args:
            person_id: The person whose choice is saved.
            agent_archetype_id: The key of the personality they picked.
            agent_name: The name they gave the assistant.

        Returns:
            The person with the new `agent_archetype_id` and `agent_name`.

        Raises:
            AgentArchetypeNotFound: No personality has this id.
            PersonNotFound: No person has this id.
        """
        self.get_agent_archetype(agent_archetype_id=agent_archetype_id)
        updated_person = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_person_agent",
            parameters={
                "_person_id": person_id,
                "_agent_archetype_id": agent_archetype_id,
                "_agent_name": agent_name,
            },
            row_model=Person,
        )
        if updated_person is None:
            raise PersonNotFound
        return updated_person

    def write_preview_reply(
        self, *, agent_archetype_id: str, agent_name: str, user_message: str
    ) -> str:
        """Ask Claude to answer one message in a personality's voice, for the settings page preview.

        The page sends the card that is selected on screen and the name typed
        for it, saved or not, so the person can hear the agent before saving
        it. The call goes through `AgentService.send_without_storing`, so it
        belongs to no session and its tokens are not counted anywhere. The reply is the text Claude wrote;
        when it has none, this method raises instead of inventing a sentence
        that would look like Claude's.

        Args:
            agent_archetype_id: The key of the personality to speak in.
            agent_name: The name the assistant goes by in the preview.
            user_message: What the person typed in the preview box.

        Returns:
            Claude's reply text.

        Raises:
            AgentArchetypeNotFound: No personality has this id.
            PreviewReplyMissing: Claude's reply has no text.
        """
        agent_archetype = self.get_agent_archetype(agent_archetype_id=agent_archetype_id)
        preview_system_prompt = PREVIEW_REPLY_SYSTEM_PROMPT.format(
            agent_voice_instruction=build_agent_voice_instruction(
                agent_name=agent_name, agent_archetype=agent_archetype
            ),
        )
        model_response = self._agent_service.send_without_storing(
            system=preview_system_prompt,
            user_message=user_message,
            max_tokens=MAX_PREVIEW_REPLY_OUTPUT_TOKENS,
            effort=PREVIEW_REPLY_EFFORT,
        )
        reply_text = extract_agent_text_from(model_response)
        if reply_text is None:
            raise PreviewReplyMissing
        return reply_text
