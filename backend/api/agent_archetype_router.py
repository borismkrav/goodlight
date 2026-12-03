"""HTTP routes for the session assistant's personalities.

The Agent settings page calls `GET /api/agent-archetypes` for its cards and
`POST /api/agent-archetypes/{agent_archetype_id}/preview-reply` when the
person runs the preview with a message they typed. Saving a person's pick and
agent name is `PUT /api/people/{person_id}/agent` in `person_router.py`, next
to the other routes that change a person, and it uses the
`AgentArchetypeServiceDependency` defined here. The functions only read the
request and call `AgentArchetypeService`.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, StringConstraints

from backend.schemas.agent_archetype_models import AgentArchetype, AgentName
from backend.user.agent_archetype_service import (
    AgentArchetypeNotFound,
    AgentArchetypeService,
    PreviewReplyMissing,
)

agent_archetypes_router = APIRouter(prefix="/agent-archetypes", tags=["Agent archetypes"])


def agent_archetype_service_from_app(request: Request) -> AgentArchetypeService:
    """Return the `AgentArchetypeService` built when the process started.

    Args:
        request: The current HTTP request. Its app holds the service.

    Returns:
        The process-wide personality service.
    """
    return request.app.state.agent_archetype_service


AgentArchetypeServiceDependency = Annotated[
    AgentArchetypeService, Depends(dependency=agent_archetype_service_from_app)
]


class PreviewReplyBody(BaseModel):
    """JSON body for `POST /api/agent-archetypes/{agent_archetype_id}/preview-reply`.

    Pydantic rejects an empty or very long message before Claude is called,
    so a blank click costs nothing and one preview cannot send a whole
    document.

    Attributes:
        agent_name: The name typed for the agent on the settings page, saved
            or not, so the preview answers under the name the person is
            trying out.
        message: What the person typed in the preview box.
    """

    agent_name: AgentName
    message: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]


class PreviewReply(BaseModel):
    """JSON response of the preview route.

    Attributes:
        reply_text: Claude's answer in the chosen personality's voice.
    """

    reply_text: str


@agent_archetypes_router.get(path="", response_model=list[AgentArchetype])
def list_agent_archetypes(
    *, agent_archetype_service: AgentArchetypeServiceDependency
) -> list[AgentArchetype]:
    """Return every personality, in the order the Agent settings page shows them."""
    return agent_archetype_service.list_agent_archetypes()


@agent_archetypes_router.post(
    path="/{agent_archetype_id}/preview-reply", response_model=PreviewReply
)
def write_preview_reply(
    *,
    agent_archetype_id: str,
    body: PreviewReplyBody,
    agent_archetype_service: AgentArchetypeServiceDependency,
) -> PreviewReply:
    """Answer the person's preview message in one personality's voice.

    Args:
        agent_archetype_id: The personality in the URL, the card selected on screen.
        body: The agent name on screen and the message the person typed.
        agent_archetype_service: The process-wide personality service.

    Raises:
        HTTPException: 404 when no personality has this id, and 502 when
            Claude's reply has no text.
    """
    try:
        reply_text = agent_archetype_service.write_preview_reply(
            agent_archetype_id=agent_archetype_id,
            agent_name=body.agent_name,
            user_message=body.message,
        )
    except AgentArchetypeNotFound:
        raise HTTPException(status_code=404, detail="agent archetype not found") from None
    except PreviewReplyMissing:
        raise HTTPException(status_code=502, detail="Claude returned no reply text.") from None
    return PreviewReply(reply_text=reply_text)
