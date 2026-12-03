"""Shared models for the session assistant's personalities and the name a person gives it.

`AgentArchetype` is one row of `planner.agent_archetype`: a personality the
assistant can speak in, which a person picks on the Agent settings page.
`PersonAgentArchetype` is that personality together with the name the person
gave the assistant, which is what a system prompt needs. `AgentName` is the
rule every route applies to that name. These are pure Pydantic definitions
with no I/O, kept apart from the gear and plan models because the session, the
schedule questions, and the settings page all read them.
"""

from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

# The longest agent name the session header has room for. The database check
# `ck_person_agent_name` uses the same number.
MAX_AGENT_NAME_LENGTH = 40

# The name a person gives the session assistant, as a route accepts it: spaces
# at either end are removed, and a blank or too long name is a 422 before
# any service runs. The save route and the preview route both use it, so the
# preview cannot accept a name that Save would refuse.
AgentName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_AGENT_NAME_LENGTH),
]


class AgentArchetype(BaseModel):
    """One personality the session assistant can speak in.

    The card fields go to the browser. `voice_prompt` is marked
    `exclude=True`, so it never leaves the server: the browser has no use for
    the instruction text, and leaving it out keeps the API to what the page
    shows.

    Attributes:
        agent_archetype_id: The short key, such as `production_assistant`.
        agent_archetype_name: The name on the card, such as "Production Assistant".
        tagline: The short line under the name, such as "Call Sheet Commander".
        description: One sentence about the personality.
        traits: The three or so tag words on the card.
        sample_quote: A short line in this voice, shown at the bottom of the card.
        avatar_path: The path of the avatar image the frontend serves.
        voice_prompt: The instruction Claude gets in every reply of a person
            who picked this personality.
        sort_order: The position of the card on the page, starting at 1.
    """

    agent_archetype_id: str
    agent_archetype_name: str
    tagline: str
    description: str
    traits: list[str] = Field(default_factory=list)
    sample_quote: str
    avatar_path: str
    voice_prompt: str = Field(exclude=True)
    sort_order: int


class PersonAgentArchetype(AgentArchetype):
    """The personality a person picked, with the name they gave the assistant.

    `planner.get_person_agent_archetype` returns this, because a system
    prompt needs both: the voice comes from the personality, and the name
    the assistant goes by comes from the person. Reading them in one row
    keeps a session reply to one extra query.

    Attributes:
        agent_name: The name the person gave the assistant, such as "Luna".
            It starts as the personality's name when the person picks a card.
    """

    agent_name: str
