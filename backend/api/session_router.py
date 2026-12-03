"""HTTP routes for every session of a person: the session rail, reading a session, and sending a message.

FastAPI reads the URL and the JSON body, calls `SessionService`, and returns the
result. Every route works on every session of the person, with or without a plan,
because a session is the same kind of object either way: the plan only changes
which checks run and what Claude is told. Reading a session and sending a message
both return a `SessionDetail`, the one payload the session screen reads. The
functions run no agent step themselves. Each route needs to know whose session it
touches, so it takes `person_id` from the `X-Person-Id` header through
`PersonIdDependency`, and the service checks that the session in the URL belongs
to that person. The functions are plain `def` so FastAPI runs the blocking
Claude and database calls on a worker thread.

When the person says they want to plan a shoot, the reply of `POST
/sessions/{session_id}/messages` carries the new plan, and the next message goes to
the same route. The plan's card buttons (confirm, approve, scout) stay under
`/plans/{plan_id}/sessions/{session_id}/...`. The gear card buttons (Save and
Unarchive) are here, under `/sessions/{session_id}/gear-proposals/...`, because gear
cards belong to a session with no plan.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from backend.api.person_dependencies import ClientClockDependency, PersonIdDependency
from backend.bin.session_service import SessionService
from backend.schemas.session_models import SessionListFilter
from backend.schemas.models import Session, SessionDetail, SessionName

sessions_router = APIRouter(prefix="/sessions", tags=["Sessions"])


def session_service_from_app(request: Request) -> SessionService:
    """Return the `SessionService` built when the process started.

    `main.py` stores that one instance on the app, so a route does not open a
    new Postgres connection.

    Args:
        request: The current HTTP request. Its app holds the service.

    Returns:
        The process-wide session service.
    """
    return request.app.state.session_service


SessionServiceDependency = Annotated[SessionService, Depends(dependency=session_service_from_app)]


class SessionMessageBody(BaseModel):
    """JSON body for `POST /api/sessions/{session_id}/messages`.

    Pydantic rejects a missing or empty `message` before any model call
    starts, so a blank sentence costs nothing.
    """

    message: str = Field(min_length=1, max_length=2000)


class SaveGearCardBody(BaseModel):
    """JSON body for the Save button of a gear card.

    The card shows a count with "+" and "-" buttons. Pydantic rejects a count
    below 1, because a person cannot own zero or a negative number of an item.
    """

    quantity: int = Field(ge=1, le=99)


class UpdateSessionNameBody(BaseModel):
    """JSON body for `PATCH /api/sessions/{session_id}/name`.

    Pydantic rejects a missing title, removes surrounding spaces, and
    rejects a title that is empty after that, so a blank rename does not
    replace the stored name. The path ends in `/name` because each PATCH
    route changes exactly the field its path names.
    """

    session_name: SessionName


class SetSessionArchivedBody(BaseModel):
    """JSON body for `POST /api/sessions/{session_id}/archive`.

    `is_archived` is true when the person archives the session and false when
    they restore it.
    """

    is_archived: bool


@sessions_router.get(path="", response_model=list[Session])
def list_sessions(
    *,
    person_id: PersonIdDependency,
    session_service: SessionServiceDependency,
    session_list_filter: SessionListFilter = "all",
    plan_id: UUID | None = None,
    search: str = "",
) -> list[Session]:
    """Return the person's sessions that the session rail's filter and search box keep, newest first.

    Args:
        person_id: The person from the `X-Person-Id` header.
        session_service: The process-wide session service.
        session_list_filter: `this_plan` for one plan's sessions, `general` for the
            sessions with no plan, or `all`.
        plan_id: The plan `this_plan` lists. Required with that filter.
        search: The text in the rail's search box. Empty keeps every session.

    Raises:
        HTTPException: HTTP 422 when the filter is `this_plan` and no
            `plan_id` was sent.
    """
    if session_list_filter == "this_plan" and plan_id is None:
        raise HTTPException(
            status_code=422, detail="the this_plan filter needs a plan_id"
        )
    return session_service.list_sessions(
        person_id=person_id,
        session_list_filter=session_list_filter,
        plan_id=plan_id,
        search_text=search,
    )


@sessions_router.post(path="", response_model=Session)
def create_session(
    *,
    person_id: PersonIdDependency,
    session_service: SessionServiceDependency,
) -> Session:
    """Start an empty session for the person in `X-Person-Id`, with no plan.

    The session is named `New Session` and Claude titles it after the first
    exchange. Nothing is sent to Claude until the first message.
    """
    return session_service.create_session(person_id=person_id)


@sessions_router.post(path="/add-gear", response_model=Session)
def start_add_gear_session(
    *,
    person_id: PersonIdDependency,
    session_service: SessionServiceDependency,
) -> Session:
    """Start a session with no plan that opens with the question "What gear would you like to add?".

    The Gear screen's Add Item button calls this, then opens the session in the
    session panel. The person answers, and Claude shows a card for each item.
    """
    return session_service.start_add_gear_session(person_id=person_id)


@sessions_router.get(path="/{session_id}/messages", response_model=SessionDetail)
def get_session(
    *,
    session_id: UUID,
    person_id: PersonIdDependency,
    session_service: SessionServiceDependency,
) -> SessionDetail:
    """Return one session as the session screen shows it, with its plan when it has one.

    The screen also calls this every few seconds while a plan's location
    search runs, so the cards appear as they are stored.

    Raises:
        SessionNotFound: The person has no session with this id.
            `plan_error_handlers.py` turns this into HTTP 404.
    """
    return session_service.get_session(person_id=person_id, session_id=session_id)


@sessions_router.post(path="/{session_id}/messages", response_model=SessionDetail)
def add_session_message(
    *,
    body: SessionMessageBody,
    session_id: UUID,
    person_id: PersonIdDependency,
    client_clock: ClientClockDependency,
    session_service: SessionServiceDependency,
) -> SessionDetail:
    """Add one message to any of the person's sessions and return the session after it is answered.

    A plan still collecting its first schedule merges the message into the
    schedule. Every other session is answered by Claude with tools, and a message
    never changes a plan's stage or its schedule: Claude proposes a change and
    the user approves it. When the message makes Claude start a plan, the
    plan's schedule is collected before the reply returns, and the reply
    carries the plan.

    Args:
        body: What the person typed.
        session_id: The session the message is stored under.
        person_id: The person from the `X-Person-Id` header.
        client_clock: The visitor's time and timezone from the
            `X-Client-Time` and `X-Client-Timezone` headers, or None.
        session_service: The process-wide session service.

    Raises:
        SessionNotFound: The person has no session with this id (HTTP 404).
        PlanNotFound: The session's plan has no row (HTTP 404).
        ReplyRejected: The session is archived, or its plan is archived,
            `failed`, or running a location search (HTTP 409).
    """
    return session_service.add_user_message(
        person_id=person_id,
        session_id=session_id,
        message=body.message,
        client_clock=client_clock,
    )


@sessions_router.patch(path="/{session_id}/name", response_model=Session)
def update_session_name(
    *,
    body: UpdateSessionNameBody,
    session_id: UUID,
    person_id: PersonIdDependency,
    session_service: SessionServiceDependency,
) -> Session:
    """Replace one session's title, with or without a plan, and return the stored row.

    The session rail calls this when the person finishes editing a name.

    Raises:
        SessionNotFound: The person has no session with this id (HTTP 404).
    """
    return session_service.update_session_name(
        person_id=person_id,
        session_id=session_id,
        session_name=body.session_name,
    )


@sessions_router.post(path="/{session_id}/archive", response_model=Session)
def set_session_archived(
    *,
    body: SetSessionArchivedBody,
    session_id: UUID,
    person_id: PersonIdDependency,
    session_service: SessionServiceDependency,
) -> Session:
    """Archive one session, or put an archived session back in the list.

    The session rail calls this from the archive button beside a session name. The
    turns stay stored.

    Raises:
        SessionNotFound: The person has no session with this id (HTTP 404).
    """
    return session_service.set_session_archived(
        person_id=person_id,
        session_id=session_id,
        is_archived=body.is_archived,
    )


@sessions_router.post(
    path="/{session_id}/gear-proposals/{gear_proposal_id}/save", response_model=SessionDetail
)
def save_gear_card(
    *,
    body: SaveGearCardBody,
    session_id: UUID,
    gear_proposal_id: UUID,
    person_id: PersonIdDependency,
    session_service: SessionServiceDependency,
) -> SessionDetail:
    """Press Save on a gear card: add its item to the person's gear and return the session.

    Args:
        body: The count the person chose on the card.
        session_id: The session the card is in.
        gear_proposal_id: The card that was pressed.
        person_id: The person from the `X-Person-Id` header.
        session_service: The process-wide session service.

    Raises:
        SessionNotFound: The person has no session with this id (HTTP 404).
        GearProposalNotFound: The session has no card with this id (HTTP 404).
        GearCardActionRejected: The card does not offer Save now (HTTP 409).
    """
    return session_service.save_gear_card(
        person_id=person_id,
        session_id=session_id,
        gear_proposal_id=gear_proposal_id,
        quantity=body.quantity,
    )


@sessions_router.post(
    path="/{session_id}/gear-proposals/{gear_proposal_id}/unarchive",
    response_model=SessionDetail,
)
def unarchive_gear_card(
    *,
    session_id: UUID,
    gear_proposal_id: UUID,
    person_id: PersonIdDependency,
    session_service: SessionServiceDependency,
) -> SessionDetail:
    """Press Unarchive on a gear card: bring the archived item back and return the session.

    Args:
        session_id: The session the card is in.
        gear_proposal_id: The card that was pressed.
        person_id: The person from the `X-Person-Id` header.
        session_service: The process-wide session service.

    Raises:
        SessionNotFound: The person has no session with this id (HTTP 404).
        GearProposalNotFound: The session has no card with this id (HTTP 404).
        GearCardActionRejected: The card does not offer Unarchive now (HTTP 409).
    """
    return session_service.unarchive_gear_card(
        person_id=person_id,
        session_id=session_id,
        gear_proposal_id=gear_proposal_id,
    )
