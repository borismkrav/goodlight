"""Checks the personality routes through FastAPI: the card list, the preview, and saving a pick and agent name.

A fake `AgentArchetypeService` stands in for the real one, so the tests run
the real routes, request validation, and error mapping with no database and
no Claude call.
"""

from datetime import UTC, datetime
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.agent_archetype_router import agent_archetypes_router
from backend.api.person_router import people_router
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.schemas.agent_archetype_models import AgentArchetype
from backend.schemas.gear_models import Person
from backend.user.agent_archetype_service import (
    AgentArchetypeNotFound,
    PreviewReplyMissing,
)
from backend.user.user_service import PersonNotFound
from tests.unit.agent_archetype_service_fake import build_agent_archetype

KNOWN_PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b1")
UNKNOWN_PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b2")
SILENT_ARCHETYPE_ID = "silent_type"


class FakeAgentArchetypeRouteService:
    """Knows the Production Assistant and one person, and records what the routes asked for."""

    def __init__(self) -> None:
        """Start with no recorded calls."""
        self.preview_requests: list[dict[str, str]] = []
        self.saved_picks: list[dict[str, object]] = []

    def list_agent_archetypes(self) -> list[AgentArchetype]:
        """Return the one known personality."""
        return [build_agent_archetype()]

    def write_preview_reply(
        self, *, agent_archetype_id: str, agent_name: str, user_message: str
    ) -> str:
        """Record the request and reply, or raise the errors the real service raises."""
        if agent_archetype_id == SILENT_ARCHETYPE_ID:
            raise PreviewReplyMissing
        if agent_archetype_id != "production_assistant":
            raise AgentArchetypeNotFound
        self.preview_requests.append(
            {
                "agent_archetype_id": agent_archetype_id,
                "agent_name": agent_name,
                "user_message": user_message,
            }
        )
        return "Call time is 17:45. Gear staged by the service elevator."

    def update_person_agent(
        self, *, person_id: UUID, agent_archetype_id: str, agent_name: str
    ) -> Person:
        """Record the pick and name and return the person, or raise for an unknown id."""
        if agent_archetype_id != "production_assistant":
            raise AgentArchetypeNotFound
        if person_id != KNOWN_PERSON_ID:
            raise PersonNotFound
        self.saved_picks.append(
            {
                "person_id": person_id,
                "agent_archetype_id": agent_archetype_id,
                "agent_name": agent_name,
            }
        )
        return Person.model_validate(
            {
                "person_id": person_id,
                "first_name": "Maya",
                "last_name": "Lin",
                "preferred_name": "Maya",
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


@pytest.fixture(name="fake_agent_archetype_service")
def fake_agent_archetype_service_fixture() -> FakeAgentArchetypeRouteService:
    """Build a fresh fake for each test."""
    return FakeAgentArchetypeRouteService()


class FakeUserService:
    """Knows one person, so the header check can tell a real id from a missing one."""

    def get_person(self, *, person_id: UUID) -> Person:
        """Return the known person, or raise for any other id."""
        if person_id != KNOWN_PERSON_ID:
            raise PersonNotFound
        return Person.model_validate(
            {
                "person_id": KNOWN_PERSON_ID,
                "first_name": "Maya",
                "last_name": "Lin",
                "preferred_name": "Maya",
                "agent_archetype_id": "production_assistant",
                "agent_name": "Luna",
                "agent_archetype_avatar_path": "/agent-archetypes/production_assistant.webp",
                "theme_preference": "system",
                "font_preference": "geist",
                "temperature_unit": "celsius",
                "distance_unit": "kilometers",
                "created_at": datetime(year=2026, month=10, day=1, tzinfo=UTC),
                "updated_at": datetime(year=2026, month=10, day=1, tzinfo=UTC),
            }
        )


@pytest.fixture(name="client")
def client_fixture(fake_agent_archetype_service: FakeAgentArchetypeRouteService) -> TestClient:
    """Mount the personality and people routers on an app that holds the fake services.

    The shared error handlers are registered as `main.py` does, because they
    turn `PersonNotFound` into the 404 the tests check.
    """
    app = FastAPI()
    register_plan_error_handlers(app=app)
    app.state.agent_archetype_service = fake_agent_archetype_service
    app.state.user_service = FakeUserService()
    app.include_router(router=agent_archetypes_router)
    app.include_router(router=people_router)
    return TestClient(app=app)


def test_the_card_list_leaves_out_the_voice_prompt(client: TestClient) -> None:
    """The browser gets every card field and never the instruction Claude reads."""
    response = client.get(url="/agent-archetypes")

    assert response.status_code == 200
    listed_archetype = response.json()[0]
    assert listed_archetype["agent_archetype_id"] == "production_assistant"
    assert listed_archetype["traits"] == ["Organized", "Rigorous", "Timely"]
    assert "voice_prompt" not in listed_archetype


def test_the_preview_returns_the_reply_for_the_typed_message(
    client: TestClient, fake_agent_archetype_service: FakeAgentArchetypeRouteService
) -> None:
    """The typed message and agent name are trimmed and handed to the service with the card's id."""
    response = client.post(
        url="/agent-archetypes/production_assistant/preview-reply",
        json={"agent_name": " Luna ", "message": "  Should we shift to sunset?  "},
    )

    assert response.status_code == 200
    assert response.json() == {
        "reply_text": "Call time is 17:45. Gear staged by the service elevator."
    }
    assert fake_agent_archetype_service.preview_requests == [
        {
            "agent_archetype_id": "production_assistant",
            "agent_name": "Luna",
            "user_message": "Should we shift to sunset?",
        }
    ]


def test_the_preview_rejects_a_blank_message_before_calling_the_service(
    client: TestClient, fake_agent_archetype_service: FakeAgentArchetypeRouteService
) -> None:
    """A blank message is a 422, so an empty click never reaches Claude."""
    response = client.post(
        url="/agent-archetypes/production_assistant/preview-reply",
        json={"agent_name": "Luna", "message": "   "},
    )

    assert response.status_code == 422
    assert fake_agent_archetype_service.preview_requests == []


@pytest.mark.parametrize(
    ("agent_archetype_id", "expected_status_code"),
    [("pirate_captain", 404), (SILENT_ARCHETYPE_ID, 502)],
)
def test_the_preview_maps_service_errors_to_status_codes(
    client: TestClient, agent_archetype_id: str, expected_status_code: int
) -> None:
    """An unknown personality is a 404, and a reply with no text is a 502."""
    response = client.post(
        url=f"/agent-archetypes/{agent_archetype_id}/preview-reply",
        json={"agent_name": "Luna", "message": "hello"},
    )

    assert response.status_code == expected_status_code


def test_saving_a_pick_and_name_returns_the_person_with_them(
    client: TestClient, fake_agent_archetype_service: FakeAgentArchetypeRouteService
) -> None:
    """Save stores the pick and the trimmed name and returns the person the page shows."""
    response = client.put(
        url=f"/people/{KNOWN_PERSON_ID}/agent",
        headers={"X-Person-Id": str(KNOWN_PERSON_ID)},
        json={"agent_archetype_id": "production_assistant", "agent_name": "  Luna  "},
    )

    assert response.status_code == 200
    assert response.json()["agent_archetype_id"] == "production_assistant"
    assert response.json()["agent_name"] == "Luna"
    assert fake_agent_archetype_service.saved_picks == [
        {
            "person_id": KNOWN_PERSON_ID,
            "agent_archetype_id": "production_assistant",
            "agent_name": "Luna",
        }
    ]


@pytest.mark.parametrize("agent_name", ["   ", "L" * 41])
def test_saving_a_blank_or_too_long_name_is_refused_before_the_service(
    client: TestClient,
    fake_agent_archetype_service: FakeAgentArchetypeRouteService,
    agent_name: str,
) -> None:
    """A blank name or one over 40 characters is a 422, so the session header never shows it."""
    response = client.put(
        url=f"/people/{KNOWN_PERSON_ID}/agent",
        headers={"X-Person-Id": str(KNOWN_PERSON_ID)},
        json={"agent_archetype_id": "production_assistant", "agent_name": agent_name},
    )

    assert response.status_code == 422
    assert fake_agent_archetype_service.saved_picks == []


@pytest.mark.parametrize(
    ("person_id", "agent_archetype_id", "expected_detail"),
    [
        (KNOWN_PERSON_ID, "pirate_captain", "agent archetype not found"),
        (UNKNOWN_PERSON_ID, "production_assistant", "person not found"),
    ],
)
def test_saving_a_pick_answers_404_for_an_unknown_personality_or_person(
    client: TestClient, person_id: UUID, agent_archetype_id: str, expected_detail: str
) -> None:
    """Each unknown id is a 404 that says which id was not found."""
    response = client.put(
        url=f"/people/{person_id}/agent",
        headers={"X-Person-Id": str(person_id)},
        json={"agent_archetype_id": agent_archetype_id, "agent_name": "Luna"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": expected_detail}
