"""Checks the People tab's routes through FastAPI: list, add several, change a role, remove.

A fake `PlanParticipantService` stands in for the real one and a fake plan
service owns one plan, so the tests run the real routes, request validation,
and error mapping with no database. A wrong rule here would let a person add
an archived contact, or answer 500 where the tab needs a sentence to show.
"""

from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.person_dependencies import person_id_from_header
from backend.api.plan_dependencies import plan_service_from_app
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.api.plan_participant_router import (
    plan_participant_router,
    plan_participant_service_from_app,
)
from backend.plan.plan_participant_service import (
    PlanParticipantNotFound,
    PlanParticipantRejected,
    PlanParticipantService,
)
from backend.plan.plan_service import PlanService
from backend.schemas.participant_models import (
    AddedPlanParticipant,
    AddPlanParticipantEntry,
    PlanParticipant,
)
from tests.unit.plan_service_fake import OwnedPlanService

PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b1")
PLAN_ID = UUID("00000000-0000-0000-0000-0000000000a1")
KNOWN_PARTICIPANT_ID = UUID("00000000-0000-0000-0000-0000000000d1")
ARCHIVED_PARTICIPANT_ID = UUID("00000000-0000-0000-0000-0000000000d2")
SECOND_PARTICIPANT_ID = UUID("00000000-0000-0000-0000-0000000000d3")
KNOWN_PLAN_PARTICIPANT_ID = UUID("00000000-0000-0000-0000-0000000000e1")
SAVED_AT = datetime(year=2026, month=10, day=27, tzinfo=UTC)


class FakePlanParticipantRouteService:
    """Knows one row, `KNOWN_PLAN_PARTICIPANT_ID`, and records what the routes sent."""

    def __init__(self) -> None:
        """Start with no recorded calls."""
        self.received_owner_person_ids: list[UUID] = []
        self.received_entries: list[AddPlanParticipantEntry] = []
        self.removed_plan_participant_ids: list[UUID] = []

    def _known_row(self, *, plan_participant_id: UUID, plan_role: str = "Model") -> PlanParticipant:
        """Return the known row, or raise as the real service does for any other id."""
        if plan_participant_id != KNOWN_PLAN_PARTICIPANT_ID:
            raise PlanParticipantNotFound
        return PlanParticipant(
            participant_id=KNOWN_PARTICIPANT_ID,
            owner_person_id=PERSON_ID,
            first_name="Maya",
            created_at=SAVED_AT,
            updated_at=SAVED_AT,
            plan_participant_id=KNOWN_PLAN_PARTICIPANT_ID,
            plan_id=PLAN_ID,
            plan_role=plan_role,
            added_to_plan_at=SAVED_AT,
            plan_participant_updated_at=SAVED_AT,
        )

    def list_plan_participants(self, *, plan_id: UUID) -> list[PlanParticipant]:
        """Return the known row."""
        return [self._known_row(plan_participant_id=KNOWN_PLAN_PARTICIPANT_ID)]

    def add_participants(
        self,
        *,
        plan_id: UUID,
        owner_person_id: UUID,
        participants: list[AddPlanParticipantEntry],
    ) -> list[AddedPlanParticipant]:
        """Record the owner and entries, refuse the archived contact, and return one id per entry."""
        self.received_owner_person_ids.append(owner_person_id)
        self.received_entries.extend(participants)
        if any(entry.participant_id == ARCHIVED_PARTICIPANT_ID for entry in participants):
            raise PlanParticipantRejected(detail="This contact is archived.")
        return [
            AddedPlanParticipant(plan_participant_id=KNOWN_PLAN_PARTICIPANT_ID)
            for _entry in participants
        ]

    def change_role(
        self, *, plan_id: UUID, plan_participant_id: UUID, plan_role: str
    ) -> PlanParticipant:
        """Return the known row with the new role."""
        return self._known_row(plan_participant_id=plan_participant_id, plan_role=plan_role)

    def remove_participant(self, *, plan_id: UUID, plan_participant_id: UUID) -> None:
        """Record the removal of the known row."""
        self._known_row(plan_participant_id=plan_participant_id)
        self.removed_plan_participant_ids.append(plan_participant_id)


@pytest.fixture(name="fake_plan_participant_service")
def fake_plan_participant_service_fixture() -> FakePlanParticipantRouteService:
    """Return the fake service the client's routes call."""
    return FakePlanParticipantRouteService()


@pytest.fixture(name="client")
def client_fixture(
    fake_plan_participant_service: FakePlanParticipantRouteService,
) -> TestClient:
    """Return a client for an app with only the plan participant router and the real error handlers."""
    app = FastAPI()
    register_plan_error_handlers(app)
    app.include_router(router=plan_participant_router, prefix="/api")
    app.dependency_overrides[plan_participant_service_from_app] = lambda: cast(
        PlanParticipantService, fake_plan_participant_service
    )
    app.dependency_overrides[plan_service_from_app] = lambda: cast(
        PlanService, OwnedPlanService(owned_plan_id=PLAN_ID)
    )
    app.dependency_overrides[person_id_from_header] = lambda: PERSON_ID
    return TestClient(app)


def test_listing_returns_the_people_on_the_plan(client: TestClient) -> None:
    """The People tab loads one row per person, with the role."""
    response = client.get(url=f"/api/plans/{PLAN_ID}/participants")

    assert response.status_code == 200
    assert response.json()[0]["plan_role"] == "Model"
    assert response.json()[0]["first_name"] == "Maya"


def test_adding_contacts_is_one_201_and_passes_the_owner(
    client: TestClient, fake_plan_participant_service: FakePlanParticipantRouteService
) -> None:
    """One request adds the whole list, and the person in `X-Person-Id` is the owner, so only their contacts can be added."""
    response = client.post(
        url=f"/api/plans/{PLAN_ID}/participants",
        json={
            "participants": [
                {"participant_id": str(KNOWN_PARTICIPANT_ID), "plan_role": "  Photographer's assistant "},
                {"participant_id": str(SECOND_PARTICIPANT_ID), "plan_role": "HMUA"},
            ]
        },
    )

    assert response.status_code == 201
    assert len(response.json()) == 2
    assert [entry.plan_role for entry in fake_plan_participant_service.received_entries] == [
        "Photographer's assistant",
        "HMUA",
    ]
    assert fake_plan_participant_service.received_owner_person_ids == [PERSON_ID]


@pytest.mark.parametrize(
    argnames="participants",
    argvalues=[
        [],
        [{"participant_id": str(KNOWN_PARTICIPANT_ID), "plan_role": "  "}],
        [
            {"participant_id": str(KNOWN_PARTICIPANT_ID), "plan_role": "Model"},
            {"participant_id": str(KNOWN_PARTICIPANT_ID), "plan_role": "HMUA"},
        ],
    ],
    ids=["an empty list", "a blank role", "the same contact twice"],
)
def test_an_invalid_list_is_a_422_and_nothing_is_sent_on(
    client: TestClient,
    fake_plan_participant_service: FakePlanParticipantRouteService,
    participants: list[dict[str, str]],
) -> None:
    """The tab gets a 422 before the service, and so the database, is called."""
    response = client.post(
        url=f"/api/plans/{PLAN_ID}/participants", json={"participants": participants}
    )

    assert response.status_code == 422
    assert fake_plan_participant_service.received_entries == []


def test_adding_an_archived_contact_is_a_409_with_a_sentence(client: TestClient) -> None:
    """The tab shows the reason the contacts were refused."""
    response = client.post(
        url=f"/api/plans/{PLAN_ID}/participants",
        json={"participants": [{"participant_id": str(ARCHIVED_PARTICIPANT_ID), "plan_role": "Model"}]},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "This contact is archived."


def test_changing_a_role_returns_the_stored_row(client: TestClient) -> None:
    """The role editor sends only the role and gets the row back."""
    response = client.patch(
        url=f"/api/plans/{PLAN_ID}/participants/{KNOWN_PLAN_PARTICIPANT_ID}/role",
        json={"plan_role": "Stylist"},
    )

    assert response.status_code == 200
    assert response.json()["plan_role"] == "Stylist"


def test_removing_is_a_204(
    client: TestClient, fake_plan_participant_service: FakePlanParticipantRouteService
) -> None:
    """A removed person answers with no body."""
    response = client.delete(url=f"/api/plans/{PLAN_ID}/participants/{KNOWN_PLAN_PARTICIPANT_ID}")

    assert response.status_code == 204
    assert fake_plan_participant_service.removed_plan_participant_ids == [KNOWN_PLAN_PARTICIPANT_ID]


def test_a_row_that_is_not_on_the_plan_is_a_404(client: TestClient) -> None:
    """Changing or removing an unknown row id is reported as missing."""
    unknown_row_url = f"/api/plans/{PLAN_ID}/participants/{uuid4()}"

    assert client.patch(url=f"{unknown_row_url}/role", json={"plan_role": "X"}).status_code == 404
    assert client.delete(url=unknown_row_url).status_code == 404


def test_a_plan_the_person_does_not_own_is_a_404(client: TestClient) -> None:
    """The plan check runs before the participants are read."""
    response = client.get(url=f"/api/plans/{uuid4()}/participants")

    assert response.status_code == 404
