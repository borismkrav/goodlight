"""Checks the session routes through FastAPI: the rail's list, rename, archive, reading, messages, and gear card buttons.

A fake `SessionService` and a fake `UserService` stand in for the real ones, so
the tests run the real routes, the `X-Person-Id` dependency, and the error
handlers with no database or Claude client.
"""

from datetime import UTC, datetime
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.agent.agent_service import SessionNotFound
from backend.api.session_router import sessions_router
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.plan.plan_service import ReplyRejected
from backend.schemas.models import Session, SessionDetail, TokenUsage
from backend.user.gear_service import GearCardActionRejected, GearProposalNotFound
from backend.user.user_service import PersonNotFound

PERSON_ID = UUID("00000000-0000-0000-0000-0000000000d1")
SESSION_ID = UUID("00000000-0000-0000-0000-0000000000e1")
OTHER_SESSION_ID = UUID("00000000-0000-0000-0000-0000000000e2")
ARCHIVED_SESSION_ID = UUID("00000000-0000-0000-0000-0000000000e3")
GEAR_CARD_ID = UUID("00000000-0000-0000-0000-0000000000f1")
SAVED_GEAR_CARD_ID = UUID("00000000-0000-0000-0000-0000000000f2")
UNKNOWN_GEAR_CARD_ID = UUID("00000000-0000-0000-0000-0000000000f3")
PERSON_HEADERS = {"X-Person-Id": str(PERSON_ID)}


def _session(*, session_id: UUID = SESSION_ID) -> Session:
    """Build a stored session that belongs to the person and to no plan."""
    return Session(
        session_id=session_id,
        person_id=PERSON_ID,
        session_name="New Session",
        created_at=datetime(year=2026, month=10, day=1, tzinfo=UTC),
    )


class FakeUserService:
    """Knows the one person, so the `X-Person-Id` dependency can check it."""

    def get_person(self, *, person_id: UUID) -> object:
        """Accept the known person and refuse any other, as the real service does."""
        if person_id != PERSON_ID:
            raise PersonNotFound
        return object()


class FakeSessionService:
    """Records what the routes asked for and refuses the way the real service does."""

    def __init__(self) -> None:
        """Start with no recorded calls."""
        self.sent_messages: list[tuple[UUID, UUID, str]] = []
        self.list_requests: list[dict[str, object]] = []
        self.renamed_to: list[str] = []
        self.archive_flags: list[bool] = []
        self.saved_gear_cards: list[tuple[UUID, int]] = []

    def create_session(self, *, person_id: UUID) -> Session:
        """Return a new empty session for the person."""
        assert person_id == PERSON_ID
        return _session()

    def list_sessions(
        self,
        *,
        person_id: UUID,
        session_list_filter: str,
        plan_id: UUID | None,
        search_text: str,
    ) -> list[Session]:
        """Record the filter the route passed and return the person's one session."""
        assert person_id == PERSON_ID
        self.list_requests.append(
            {"session_list_filter": session_list_filter, "plan_id": plan_id, "search_text": search_text}
        )
        return [_session()]

    def update_session_name(
        self, *, person_id: UUID, session_id: UUID, session_name: str
    ) -> Session:
        """Record the new name, or raise for a session the person does not own."""
        if session_id != SESSION_ID:
            raise SessionNotFound
        self.renamed_to.append(session_name)
        return _session().model_copy(update={"session_name": session_name})

    def set_session_archived(
        self, *, person_id: UUID, session_id: UUID, is_archived: bool
    ) -> Session:
        """Record the new flag and return the session with it."""
        self.archive_flags.append(is_archived)
        return _session().model_copy(update={"is_archived": is_archived})

    def get_session(self, *, person_id: UUID, session_id: UUID) -> SessionDetail:
        """Return an empty session, or raise for a session the person does not own."""
        if session_id != SESSION_ID:
            raise SessionNotFound
        return SessionDetail(
            session=_session(),
            messages=[],
            token_usage=TokenUsage(input_tokens=0, output_tokens=0, cost_usd=0),
        )

    def add_user_message(
        self,
        *,
        person_id: UUID,
        session_id: UUID,
        message: str,
        client_clock: object,
    ) -> SessionDetail:
        """Record the message, or refuse an archived or missing session."""
        if session_id == ARCHIVED_SESSION_ID:
            raise ReplyRejected(detail="this session is archived")
        self.sent_messages.append((person_id, session_id, message))
        return self.get_session(person_id=person_id, session_id=session_id)

    def save_gear_card(
        self, *, person_id: UUID, session_id: UUID, gear_proposal_id: UUID, quantity: int
    ) -> SessionDetail:
        """Record the count, or refuse an unknown or already saved card."""
        if gear_proposal_id == SAVED_GEAR_CARD_ID:
            raise GearCardActionRejected(detail="this card cannot be saved, it is saved")
        if gear_proposal_id != GEAR_CARD_ID:
            raise GearProposalNotFound
        self.saved_gear_cards.append((gear_proposal_id, quantity))
        return self.get_session(person_id=person_id, session_id=session_id)


@pytest.fixture(name="fake_session_service")
def fake_session_service_fixture() -> FakeSessionService:
    """Return the fake service the test client's app uses."""
    return FakeSessionService()


@pytest.fixture(name="client")
def client_fixture(fake_session_service: FakeSessionService) -> TestClient:
    """Build an app with the real session router and the fake services."""
    app = FastAPI()
    app.state.user_service = FakeUserService()
    app.state.session_service = fake_session_service
    register_plan_error_handlers(app)
    app.include_router(router=sessions_router)
    return TestClient(app=app)


def test_a_session_route_without_the_header_is_a_400(client: TestClient) -> None:
    """A request that names no person is refused before any service call."""
    assert client.get(url="/sessions").status_code == 400


def test_creating_a_session_returns_an_empty_session_with_no_plan(client: TestClient) -> None:
    """The new session belongs to the person and has no `plan_id`."""
    response = client.post(url="/sessions", headers=PERSON_HEADERS)

    assert response.status_code == 200
    assert response.json()["person_id"] == str(PERSON_ID)
    assert response.json()["plan_id"] is None


def test_listing_sessions_returns_the_persons_sessions(client: TestClient) -> None:
    """The session list is the service's list for the header person."""
    response = client.get(url="/sessions", headers=PERSON_HEADERS)

    assert [session["session_id"] for session in response.json()] == [str(SESSION_ID)]


def test_listing_sessions_passes_the_filter_plan_and_search(
    client: TestClient, fake_session_service: FakeSessionService
) -> None:
    """The rail's filter, plan, and search text reach the service unchanged."""
    plan_id = UUID("00000000-0000-0000-0000-0000000000f1")

    response = client.get(
        url="/sessions",
        headers=PERSON_HEADERS,
        params={"session_list_filter": "this_plan", "plan_id": str(plan_id), "search": "miami"},
    )

    assert response.status_code == 200
    assert fake_session_service.list_requests == [
        {"session_list_filter": "this_plan", "plan_id": plan_id, "search_text": "miami"}
    ]


def test_listing_sessions_defaults_to_all(
    client: TestClient, fake_session_service: FakeSessionService
) -> None:
    """With no filter, every session of the person is listed."""
    client.get(url="/sessions", headers=PERSON_HEADERS)

    assert fake_session_service.list_requests[0]["session_list_filter"] == "all"


def test_the_this_plan_filter_without_a_plan_is_a_422(client: TestClient) -> None:
    """"This plan" means nothing without a plan id."""
    response = client.get(
        url="/sessions", headers=PERSON_HEADERS, params={"session_list_filter": "this_plan"}
    )

    assert response.status_code == 422


def test_an_unknown_filter_is_a_422(client: TestClient) -> None:
    """Only the three rail filters are accepted."""
    response = client.get(
        url="/sessions", headers=PERSON_HEADERS, params={"session_list_filter": "archived"}
    )

    assert response.status_code == 422


def test_renaming_a_session_stores_the_trimmed_name(
    client: TestClient, fake_session_service: FakeSessionService
) -> None:
    """The body's spaces are removed before the service runs."""
    response = client.patch(
        url=f"/sessions/{SESSION_ID}/name",
        headers=PERSON_HEADERS,
        json={"session_name": "  Golden hour  "},
    )

    assert response.status_code == 200
    assert response.json()["session_name"] == "Golden hour"
    assert fake_session_service.renamed_to == ["Golden hour"]


def test_renaming_a_session_the_person_does_not_own_is_a_404(client: TestClient) -> None:
    """A missing session is reported the same way as on the other session routes."""
    response = client.patch(
        url=f"/sessions/{OTHER_SESSION_ID}/name",
        headers=PERSON_HEADERS,
        json={"session_name": "Mine now"},
    )

    assert response.status_code == 404


def test_archiving_a_session_returns_it_with_the_flag(
    client: TestClient, fake_session_service: FakeSessionService
) -> None:
    """The archive route stores the flag the body sends."""
    response = client.post(
        url=f"/sessions/{SESSION_ID}/archive",
        headers=PERSON_HEADERS,
        json={"is_archived": True},
    )

    assert response.status_code == 200
    assert response.json()["is_archived"] is True
    assert fake_session_service.archive_flags == [True]


def test_a_message_reaches_the_service_with_the_header_person(
    client: TestClient, fake_session_service: FakeSessionService
) -> None:
    """The route stores the message for the person the browser chose."""
    response = client.post(
        url=f"/sessions/{SESSION_ID}/messages",
        headers=PERSON_HEADERS,
        json={"message": "I want to plan a shoot"},
    )

    assert response.status_code == 200
    assert fake_session_service.sent_messages == [
        (PERSON_ID, SESSION_ID, "I want to plan a shoot")
    ]
    assert response.json()["session"]["plan_id"] is None


def test_an_empty_message_is_a_422(client: TestClient) -> None:
    """A blank message is refused before any model call."""
    response = client.post(
        url=f"/sessions/{SESSION_ID}/messages",
        headers=PERSON_HEADERS,
        json={"message": ""},
    )

    assert response.status_code == 422


def test_a_session_the_person_does_not_own_is_a_404(client: TestClient) -> None:
    """A missing or foreign session is reported as missing."""
    response = client.get(
        url=f"/sessions/{OTHER_SESSION_ID}/messages", headers=PERSON_HEADERS
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "session not found"}


def test_a_refused_message_is_a_409_with_the_reason(client: TestClient) -> None:
    """An archived session answers 409 and says why."""
    response = client.post(
        url=f"/sessions/{ARCHIVED_SESSION_ID}/messages",
        headers=PERSON_HEADERS,
        json={"message": "hello"},
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "this session is archived"}


def test_save_on_a_gear_card_passes_the_chosen_count(
    client: TestClient, fake_session_service: FakeSessionService
) -> None:
    """The count the person set on the card reaches the service."""
    response = client.post(
        url=f"/sessions/{SESSION_ID}/gear-proposals/{GEAR_CARD_ID}/save",
        headers=PERSON_HEADERS,
        json={"quantity": 2},
    )

    assert response.status_code == 200
    assert fake_session_service.saved_gear_cards == [(GEAR_CARD_ID, 2)]


def test_a_gear_card_count_below_one_is_refused(
    client: TestClient, fake_session_service: FakeSessionService
) -> None:
    """A person cannot own zero of an item, so the count is refused before the service runs."""
    response = client.post(
        url=f"/sessions/{SESSION_ID}/gear-proposals/{GEAR_CARD_ID}/save",
        headers=PERSON_HEADERS,
        json={"quantity": 0},
    )

    assert response.status_code == 422
    assert fake_session_service.saved_gear_cards == []


def test_an_unknown_gear_card_is_a_404_and_a_used_one_is_a_409(client: TestClient) -> None:
    """A card id the session does not have is missing; a card already saved says why it refused."""
    unknown_card_response = client.post(
        url=f"/sessions/{SESSION_ID}/gear-proposals/{UNKNOWN_GEAR_CARD_ID}/save",
        headers=PERSON_HEADERS,
        json={"quantity": 1},
    )
    saved_card_response = client.post(
        url=f"/sessions/{SESSION_ID}/gear-proposals/{SAVED_GEAR_CARD_ID}/save",
        headers=PERSON_HEADERS,
        json={"quantity": 1},
    )

    assert unknown_card_response.status_code == 404
    assert unknown_card_response.json() == {"detail": "gear card not found"}
    assert saved_card_response.status_code == 409
