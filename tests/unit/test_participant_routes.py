"""Checks the Contacts page's routes through FastAPI: list, create, read, replace, archive, delete, and the avatar photo.

A fake `ParticipantService` stands in for the real one and a fixed person id
stands in for `X-Person-Id`, so the tests run the real routes, request
validation, and error mapping with no database. A wrong rule here would let a
contact with no name be saved, or answer 500 for a contact that is not the
person's.
"""

from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.image_upload import MAX_IMAGE_UPLOAD_BYTES
from backend.api.participant_router import (
    participant_router,
    participant_service_from_app,
)
from backend.api.person_dependencies import person_id_from_header
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.bin.uploaded_image import UnreadableImage
from backend.schemas.participant_models import (
    Participant,
    ParticipantEntry,
    ParticipantPhoto,
)
from backend.user.participant_service import ParticipantNotFound, ParticipantService

PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b1")
KNOWN_PARTICIPANT_ID = UUID("00000000-0000-0000-0000-0000000000d1")
SAVED_AT = datetime(year=2026, month=10, day=27, tzinfo=UTC)
KNOWN_PARTICIPANT_PHOTO_URL = f"/api/participants/{KNOWN_PARTICIPANT_ID}/photo"
STORED_JPEG_BYTES = b"\xff\xd8\xff stored jpeg"
UNREADABLE_UPLOAD_BYTES = b"not an image"


class FakeParticipantRouteService:
    """Knows one contact, `KNOWN_PARTICIPANT_ID`, and records what the routes sent."""

    def __init__(self) -> None:
        """Start with no recorded calls."""
        self.received_owner_person_ids: list[UUID] = []
        self.received_entries: list[ParticipantEntry] = []
        self.deleted_participant_ids: list[UUID] = []
        self.uploaded_photo_bytes: list[bytes] = []
        self.has_photo = True

    def _known_participant(self, *, participant_id: UUID) -> Participant:
        """Return the known contact, or raise as the real service does for any other id."""
        if participant_id != KNOWN_PARTICIPANT_ID:
            raise ParticipantNotFound
        return Participant(
            participant_id=KNOWN_PARTICIPANT_ID,
            owner_person_id=PERSON_ID,
            first_name="Maya",
            created_at=SAVED_AT,
            updated_at=SAVED_AT,
        )

    def list_participants(self, *, owner_person_id: UUID) -> list[Participant]:
        """Record the owner and return the known contact."""
        self.received_owner_person_ids.append(owner_person_id)
        return [self._known_participant(participant_id=KNOWN_PARTICIPANT_ID)]

    def get_participant(self, *, owner_person_id: UUID, participant_id: UUID) -> Participant:
        """Return the known contact."""
        return self._known_participant(participant_id=participant_id)

    def create_participant(
        self, *, owner_person_id: UUID, participant_entry: ParticipantEntry
    ) -> Participant:
        """Record the entry and return the known contact with its names."""
        self.received_entries.append(participant_entry)
        return self._known_participant(participant_id=KNOWN_PARTICIPANT_ID).model_copy(
            update={"first_name": participant_entry.first_name}
        )

    def update_participant(
        self,
        *,
        owner_person_id: UUID,
        participant_id: UUID,
        participant_entry: ParticipantEntry,
    ) -> Participant:
        """Record the entry and return the known contact with its names."""
        self.received_entries.append(participant_entry)
        return self._known_participant(participant_id=participant_id).model_copy(
            update={"first_name": participant_entry.first_name}
        )

    def set_participant_archived(
        self, *, owner_person_id: UUID, participant_id: UUID, is_archived: bool
    ) -> Participant:
        """Return the known contact with the new flag."""
        return self._known_participant(participant_id=participant_id).model_copy(
            update={"is_archived": is_archived}
        )

    def delete_participant(self, *, owner_person_id: UUID, participant_id: UUID) -> None:
        """Record the delete of the known contact."""
        self._known_participant(participant_id=participant_id)
        self.deleted_participant_ids.append(participant_id)

    def store_participant_photo(
        self, *, owner_person_id: UUID, participant_id: UUID, uploaded_image_bytes: bytes
    ) -> Participant:
        """Record the upload, refusing an unknown id or unreadable bytes as the real service does."""
        known_participant = self._known_participant(participant_id=participant_id)
        if uploaded_image_bytes == UNREADABLE_UPLOAD_BYTES:
            raise UnreadableImage
        self.uploaded_photo_bytes.append(uploaded_image_bytes)
        self.has_photo = True
        return known_participant.model_copy(update={"photo_updated_at": SAVED_AT})

    def remove_participant_photo(self, *, owner_person_id: UUID, participant_id: UUID) -> Participant:
        """Forget the photo, or raise for an unknown id."""
        known_participant = self._known_participant(participant_id=participant_id)
        self.has_photo = False
        return known_participant

    def get_participant_photo(self, *, participant_id: UUID) -> ParticipantPhoto | None:
        """Return the stored JPEG while the known contact has a photo."""
        if participant_id != KNOWN_PARTICIPANT_ID or not self.has_photo:
            return None
        return ParticipantPhoto(photo_bytes=STORED_JPEG_BYTES)


@pytest.fixture(name="fake_participant_service")
def fake_participant_service_fixture() -> FakeParticipantRouteService:
    """Return the fake service the client's routes call."""
    return FakeParticipantRouteService()


@pytest.fixture(name="client")
def client_fixture(fake_participant_service: FakeParticipantRouteService) -> TestClient:
    """Return a client for an app with only the participant router and the real error handlers."""
    app = FastAPI()
    register_plan_error_handlers(app)
    app.include_router(router=participant_router, prefix="/api")
    app.dependency_overrides[participant_service_from_app] = lambda: cast(
        ParticipantService, fake_participant_service
    )
    app.dependency_overrides[person_id_from_header] = lambda: PERSON_ID
    return TestClient(app)


def test_listing_passes_the_person_as_the_owner(
    client: TestClient, fake_participant_service: FakeParticipantRouteService
) -> None:
    """The list is scoped to the person in `X-Person-Id`, so contacts are not global."""
    response = client.get(url="/api/participants")

    assert response.status_code == 200
    assert response.json()[0]["participant_id"] == str(KNOWN_PARTICIPANT_ID)
    assert fake_participant_service.received_owner_person_ids == [PERSON_ID]


def test_creating_a_contact_is_a_201(client: TestClient) -> None:
    """Saving the Add contact form returns the stored contact."""
    response = client.post(
        url="/api/participants",
        json={
            "first_name": " Maya ",
            "contact_channels": [{"channel_type": "email", "contact_address": "Maya@X.com"}],
        },
    )

    assert response.status_code == 201
    assert response.json()["first_name"] == "Maya"


def test_the_service_receives_cleaned_channel_addresses(
    client: TestClient, fake_participant_service: FakeParticipantRouteService
) -> None:
    """The route cleans an address before the service sees it, so the unique key can catch a duplicate."""
    client.post(
        url="/api/participants",
        json={
            "first_name": "Maya",
            "contact_channels": [{"channel_type": "email", "contact_address": "Maya@X.com"}],
        },
    )

    channel_addresses = [
        channel.contact_address
        for channel in fake_participant_service.received_entries[0].contact_channels
    ]
    assert channel_addresses == ["maya@x.com"]


def test_a_contact_with_only_a_display_name_is_a_422(client: TestClient) -> None:
    """The form gets a reason it can show, not a database error."""
    response = client.post(url="/api/participants", json={"display_name": "MJ"})

    assert response.status_code == 422
    assert "first name or a last name" in response.text


def test_reading_a_contact_returns_it(client: TestClient) -> None:
    """The edit form loads the contact by its id."""
    response = client.get(url=f"/api/participants/{KNOWN_PARTICIPANT_ID}")

    assert response.status_code == 200
    assert response.json()["first_name"] == "Maya"


def test_replacing_a_contact_sends_the_whole_form_to_the_service(
    client: TestClient, fake_participant_service: FakeParticipantRouteService
) -> None:
    """The PUT body is the whole form, so the service receives every field of it."""
    response = client.put(
        url=f"/api/participants/{KNOWN_PARTICIPANT_ID}", json={"first_name": "Maya", "last_name": "Lin"}
    )

    assert response.status_code == 200
    assert fake_participant_service.received_entries[0].last_name == "Lin"


def test_archiving_returns_the_flag(client: TestClient) -> None:
    """Archive and Unarchive send the flag and get the contact back."""
    response = client.put(
        url=f"/api/participants/{KNOWN_PARTICIPANT_ID}/archived", json={"is_archived": True}
    )

    assert response.status_code == 200
    assert response.json()["is_archived"] is True


def test_deleting_is_a_204(
    client: TestClient, fake_participant_service: FakeParticipantRouteService
) -> None:
    """A deleted contact answers with no body."""
    response = client.delete(url=f"/api/participants/{KNOWN_PARTICIPANT_ID}")

    assert response.status_code == 204
    assert fake_participant_service.deleted_participant_ids == [KNOWN_PARTICIPANT_ID]


def test_a_contact_that_is_not_the_persons_is_a_404(client: TestClient) -> None:
    """Reading, replacing, archiving, or deleting an unknown contact id is reported as missing."""
    unknown_contact_url = f"/api/participants/{uuid4()}"

    assert client.get(url=unknown_contact_url).status_code == 404
    assert client.put(url=unknown_contact_url, json={"first_name": "X"}).status_code == 404
    assert client.put(url=f"{unknown_contact_url}/archived", json={"is_archived": True}).status_code == 404
    assert client.delete(url=unknown_contact_url).status_code == 404


def test_uploading_a_photo_hands_the_file_bytes_to_the_service(
    client: TestClient, fake_participant_service: FakeParticipantRouteService
) -> None:
    """The contact form sends the file as a multipart field named `photo`, and gets the new `photo_url` back."""
    response = client.put(
        url=KNOWN_PARTICIPANT_PHOTO_URL,
        files={"photo": ("maya.png", b"png bytes", "image/png")},
    )

    assert response.status_code == 200
    assert fake_participant_service.uploaded_photo_bytes == [b"png bytes"]
    assert response.json()["photo_url"].startswith(KNOWN_PARTICIPANT_PHOTO_URL)


def test_uploading_a_photo_over_the_size_limit_is_a_413(
    client: TestClient, fake_participant_service: FakeParticipantRouteService
) -> None:
    """A file one byte over the limit is refused and never reaches the service."""
    response = client.put(
        url=KNOWN_PARTICIPANT_PHOTO_URL,
        files={"photo": ("big.jpg", b"0" * (MAX_IMAGE_UPLOAD_BYTES + 1), "image/jpeg")},
    )

    assert response.status_code == 413
    assert fake_participant_service.uploaded_photo_bytes == []


@pytest.mark.parametrize(
    argnames=("photo_url", "uploaded_bytes", "expected_status_code"),
    argvalues=[
        (KNOWN_PARTICIPANT_PHOTO_URL, UNREADABLE_UPLOAD_BYTES, 422),
        (f"/api/participants/{uuid4()}/photo", b"png bytes", 404),
    ],
)
def test_uploading_a_photo_says_why_it_was_refused(
    client: TestClient, photo_url: str, uploaded_bytes: bytes, expected_status_code: int
) -> None:
    """A file that is not an image is a 422, and a contact that is not the person's is a 404."""
    response = client.put(url=photo_url, files={"photo": ("file.png", uploaded_bytes, "image/png")})

    assert response.status_code == expected_status_code


def test_the_photo_route_returns_the_jpeg_with_a_long_cache_time(client: TestClient) -> None:
    """The avatar `<img>` gets the image bytes, which the browser may keep for a year."""
    response = client.get(url=KNOWN_PARTICIPANT_PHOTO_URL)

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert "immutable" in response.headers["cache-control"]
    assert response.content == STORED_JPEG_BYTES


def test_the_photo_route_needs_no_person_header() -> None:
    """An `<img>` tag cannot send `X-Person-Id`, so the photo route must answer without it."""
    fake_participant_service = FakeParticipantRouteService()
    app = FastAPI()
    register_plan_error_handlers(app)
    app.include_router(router=participant_router, prefix="/api")
    app.dependency_overrides[participant_service_from_app] = lambda: cast(
        ParticipantService, fake_participant_service
    )

    response = TestClient(app).get(url=KNOWN_PARTICIPANT_PHOTO_URL)

    assert response.status_code == 200


def test_removing_a_photo_leaves_no_photo_to_load(client: TestClient) -> None:
    """After removal the photo path is a 404, so no avatar can show the old photo."""
    remove_response = client.delete(url=KNOWN_PARTICIPANT_PHOTO_URL)
    photo_response = client.get(url=KNOWN_PARTICIPANT_PHOTO_URL)

    assert remove_response.status_code == 200
    assert photo_response.status_code == 404


def test_removing_the_photo_of_a_contact_that_is_not_the_persons_is_a_404(client: TestClient) -> None:
    """A stale contact id cannot be used to change anything."""
    response = client.delete(url=f"/api/participants/{uuid4()}/photo")

    assert response.status_code == 404
