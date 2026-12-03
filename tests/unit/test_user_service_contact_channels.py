"""Checks how `UserService` stores, edits, and removes contact channels and reports what went wrong.

The fake database keeps the arguments of the contact channel stored functions
and can raise the `UniqueViolation` Postgres raises for a duplicate address,
so the tests see what reaches the database and how each failure is reported.
No database is opened.
"""

from datetime import UTC, datetime
from typing import cast
from uuid import UUID

import pytest
from psycopg.errors import UniqueViolation

from backend.bin.db_service import DbService
from backend.schemas.contact_channel_models import ContactChannel, ContactChannelEntry
from backend.user.user_service import (
    ContactChannelNotFound,
    DuplicateContactAddress,
    PersonNotFound,
    UserService,
)
from tests.unit.stored_function_db_fake import StoredFunctionDbFake

KNOWN_PERSON_ID = UUID("00000000-0000-0000-0000-0000000000c2")
UNKNOWN_PERSON_ID = UUID("00000000-0000-0000-0000-0000000000c9")
KNOWN_CONTACT_CHANNEL_ID = UUID("00000000-0000-0000-0000-0000000000e1")
UNKNOWN_CONTACT_CHANNEL_ID = UUID("00000000-0000-0000-0000-0000000000e9")
STORED_CONTACT_ADDRESS = "kai@example.com"


def build_stored_contact_channel(*, channel_type: str, contact_address: str) -> ContactChannel:
    """Build the known channel as `planner.contact_channel` would return it."""
    return ContactChannel.model_validate(
        {
            "contact_channel_id": KNOWN_CONTACT_CHANNEL_ID,
            "person_id": KNOWN_PERSON_ID,
            "channel_type": channel_type,
            "contact_address": contact_address,
            "created_at": datetime(year=2026, month=10, day=18, tzinfo=UTC),
        }
    )


class RecordingContactChannelDb(StoredFunctionDbFake):
    """Stand-in for `DbService` that keeps what the contact channel stored functions received.

    It knows one person with one channel whose address is
    `STORED_CONTACT_ADDRESS`. Writing that address again raises
    `UniqueViolation`, as `uq_contact_channel_person_contact_address` does.
    """

    def __init__(self) -> None:
        """Start with no recorded writes."""
        self.written_contact_addresses: list[str] = []

    def insert_contact_channel(
        self, *, person_id: UUID, channel_type: str, contact_address: str
    ) -> ContactChannel | None:
        """Return no row for an unknown person, as the select from `planner.person` does."""
        if person_id != KNOWN_PERSON_ID:
            return None
        self._refuse_stored_address(contact_address=contact_address)
        self.written_contact_addresses.append(contact_address)
        return build_stored_contact_channel(
            channel_type=channel_type, contact_address=contact_address
        )

    def update_contact_channel(
        self,
        *,
        person_id: UUID,
        contact_channel_id: UUID,
        channel_type: str,
        contact_address: str,
    ) -> ContactChannel | None:
        """Return no row when the person has no channel with this id."""
        if person_id != KNOWN_PERSON_ID or contact_channel_id != KNOWN_CONTACT_CHANNEL_ID:
            return None
        self._refuse_stored_address(contact_address=contact_address)
        self.written_contact_addresses.append(contact_address)
        return build_stored_contact_channel(
            channel_type=channel_type, contact_address=contact_address
        )

    def delete_contact_channel(
        self, *, person_id: UUID, contact_channel_id: UUID
    ) -> ContactChannel | None:
        """Return the removed row, or no row when the person has no channel with this id."""
        if person_id != KNOWN_PERSON_ID or contact_channel_id != KNOWN_CONTACT_CHANNEL_ID:
            return None
        return build_stored_contact_channel(
            channel_type="email", contact_address=STORED_CONTACT_ADDRESS
        )

    def _refuse_stored_address(self, *, contact_address: str) -> None:
        """Raise what Postgres raises when the address is already stored for the person."""
        if contact_address == STORED_CONTACT_ADDRESS:
            raise UniqueViolation("duplicate key value violates unique constraint")


@pytest.fixture(name="recording_db")
def recording_db_fixture() -> RecordingContactChannelDb:
    """Return the fake database the service under test writes to."""
    return RecordingContactChannelDb()


@pytest.fixture(name="user_service")
def user_service_fixture(recording_db: RecordingContactChannelDb) -> UserService:
    """Build the real service on top of the fake database."""
    return UserService(db_service=cast(DbService, recording_db))


def test_add_contact_channel_stores_the_cleaned_address(
    user_service: UserService, recording_db: RecordingContactChannelDb
) -> None:
    """The address reaches the stored function in the form `ContactChannelEntry` gave it."""
    contact_channel_entry = ContactChannelEntry(channel_type="mobile", contact_address="+1 305 555 1234")

    added_contact_channel = user_service.add_contact_channel(
        person_id=KNOWN_PERSON_ID, contact_channel_entry=contact_channel_entry
    )

    assert recording_db.written_contact_addresses == ["+13055551234"]
    assert added_contact_channel.channel_type == "mobile"


def test_add_contact_channel_for_an_unknown_person_raises_person_not_found(
    user_service: UserService,
) -> None:
    """No row back from the insert means the person id matched nobody."""
    contact_channel_entry = ContactChannelEntry(channel_type="website", contact_address="kai.photo")

    with pytest.raises(PersonNotFound):
        user_service.add_contact_channel(
            person_id=UNKNOWN_PERSON_ID, contact_channel_entry=contact_channel_entry
        )


def test_add_contact_channel_reports_a_typed_variant_of_a_stored_email_as_a_duplicate(
    user_service: UserService,
) -> None:
    """`Kai@Example.com` is lowercased first, so the unique key sees the stored address."""
    contact_channel_entry = ContactChannelEntry(channel_type="email", contact_address="Kai@Example.com")

    with pytest.raises(DuplicateContactAddress):
        user_service.add_contact_channel(
            person_id=KNOWN_PERSON_ID, contact_channel_entry=contact_channel_entry
        )


def test_update_contact_channel_reports_a_duplicate_address(user_service: UserService) -> None:
    """Editing a channel to an address the person already has is refused the same way as adding it."""
    contact_channel_entry = ContactChannelEntry(channel_type="email", contact_address=STORED_CONTACT_ADDRESS)

    with pytest.raises(DuplicateContactAddress):
        user_service.update_contact_channel(
            person_id=KNOWN_PERSON_ID,
            contact_channel_id=KNOWN_CONTACT_CHANNEL_ID,
            contact_channel_entry=contact_channel_entry,
        )


def test_update_contact_channel_of_another_person_raises_not_found(user_service: UserService) -> None:
    """A channel id paired with the wrong person matches no row."""
    contact_channel_entry = ContactChannelEntry(channel_type="x", contact_address="kai")

    with pytest.raises(ContactChannelNotFound):
        user_service.update_contact_channel(
            person_id=UNKNOWN_PERSON_ID,
            contact_channel_id=KNOWN_CONTACT_CHANNEL_ID,
            contact_channel_entry=contact_channel_entry,
        )


def test_delete_contact_channel_of_an_unknown_id_raises_not_found(user_service: UserService) -> None:
    """A delete that removed nothing is reported, so the page knows its list was out of date."""
    with pytest.raises(ContactChannelNotFound):
        user_service.delete_contact_channel(
            person_id=KNOWN_PERSON_ID, contact_channel_id=UNKNOWN_CONTACT_CHANNEL_ID
        )
