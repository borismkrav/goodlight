"""Checks that `ParticipantService` keeps each person's contact list apart, reports a missing contact, and stores avatar photos as square JPEGs.

A fake database keeps the contacts in memory, so no Postgres is needed. A wrong
rule here would let one person read, change, archive, or delete another
person's contacts, or lose the channel list a save was meant to replace.
"""

import io
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from PIL import Image

from backend.bin.db_service import DbService
from backend.bin.uploaded_image import UnreadableImage
from backend.schemas.contact_channel_models import ContactChannel, ContactChannelEntry
from backend.schemas.participant_models import (
    DeletedParticipant,
    Participant,
    ParticipantEntry,
    ParticipantPhoto,
)
from backend.user.participant_service import ParticipantNotFound, ParticipantService
from backend.user.person_photo_image import PERSON_PHOTO_SIDE_PX
from backend.user.user_service import PersonNotFound
from tests.unit.stored_function_db_fake import StoredFunctionDbFake

OWNER_PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b1")
OTHER_PERSON_ID = UUID("00000000-0000-0000-0000-0000000000b2")
SAVED_AT = datetime(year=2026, month=10, day=27, hour=12, tzinfo=UTC)
EDITOR_STATE: dict[str, Any] = {"root": {"children": [], "type": "root"}}


def build_channel_rows(*, participant_id: UUID, channel_entries: list[dict[str, str]]) -> list[ContactChannel]:
    """Build the stored channel rows a database would hold for the entries the service sent."""
    return [
        ContactChannel(
            contact_channel_id=uuid4(),
            participant_id=participant_id,
            channel_type=channel_entry["channel_type"],  # type: ignore[arg-type]
            contact_address=channel_entry["contact_address"],
            created_at=SAVED_AT,
        )
        for channel_entry in channel_entries
    ]


class ParticipantDb(StoredFunctionDbFake):
    """Stand-in for `DbService` that keeps the contacts in memory.

    Each method is named after the stored function it fakes.
    """

    def __init__(self) -> None:
        """Start with no contacts and two known app users."""
        self.participants: dict[UUID, Participant] = {}
        self.stored_photo_bytes: dict[UUID, bytes] = {}
        self.known_person_ids = {OWNER_PERSON_ID, OTHER_PERSON_ID}

    def _owned_participant(
        self, *, owner_person_id: UUID, participant_id: UUID
    ) -> Participant | None:
        """Return the contact only when it belongs to the owner."""
        stored_participant = self.participants.get(participant_id)
        if stored_participant is None or stored_participant.owner_person_id != owner_person_id:
            return None
        return stored_participant

    def list_participants(self, *, owner_person_id: UUID) -> list[Participant]:
        """Return the owner's contacts."""
        return [
            participant
            for participant in self.participants.values()
            if participant.owner_person_id == owner_person_id
        ]

    def get_participant(
        self, *, owner_person_id: UUID, participant_id: UUID
    ) -> Participant | None:
        """Return the contact only when it belongs to the owner."""
        return self._owned_participant(
            owner_person_id=owner_person_id, participant_id=participant_id
        )

    def insert_participant(
        self,
        *,
        owner_person_id: UUID,
        first_name: str | None,
        last_name: str | None,
        display_name: str | None,
        notes_json: dict[str, Any] | None,
        notes_text: str,
        contact_channels: list[dict[str, str]],
    ) -> Participant | None:
        """Add a contact for a known owner, or return None for an unknown one."""
        if owner_person_id not in self.known_person_ids:
            return None
        participant_id = uuid4()
        new_participant = Participant(
            participant_id=participant_id,
            owner_person_id=owner_person_id,
            first_name=first_name,
            last_name=last_name,
            display_name=display_name,
            notes_json=notes_json,
            notes_text=notes_text,
            created_at=SAVED_AT,
            updated_at=SAVED_AT,
            contact_channels=build_channel_rows(
                participant_id=participant_id, channel_entries=contact_channels
            ),
        )
        self.participants[participant_id] = new_participant
        return new_participant

    def update_participant(
        self,
        *,
        owner_person_id: UUID,
        participant_id: UUID,
        first_name: str | None,
        last_name: str | None,
        display_name: str | None,
        notes_json: dict[str, Any] | None,
        notes_text: str,
        contact_channels: list[dict[str, str]],
    ) -> Participant | None:
        """Replace a contact of the owner, keeping its archive flag, or return None."""
        stored_participant = self._owned_participant(
            owner_person_id=owner_person_id, participant_id=participant_id
        )
        if stored_participant is None:
            return None
        updated_participant = stored_participant.model_copy(
            update={
                "first_name": first_name,
                "last_name": last_name,
                "display_name": display_name,
                "notes_json": notes_json,
                "notes_text": notes_text,
                "contact_channels": build_channel_rows(
                    participant_id=participant_id, channel_entries=contact_channels
                ),
            }
        )
        self.participants[participant_id] = updated_participant
        return updated_participant

    def set_participant_archived(
        self, *, owner_person_id: UUID, participant_id: UUID, is_archived: bool
    ) -> Participant | None:
        """Set the archive flag of a contact of the owner, or return None."""
        stored_participant = self._owned_participant(
            owner_person_id=owner_person_id, participant_id=participant_id
        )
        if stored_participant is None:
            return None
        changed_participant = stored_participant.model_copy(
            update={"is_archived": is_archived}
        )
        self.participants[participant_id] = changed_participant
        return changed_participant

    def delete_participant(
        self, *, owner_person_id: UUID, participant_id: UUID
    ) -> DeletedParticipant | None:
        """Remove a contact of the owner and return its id, or return None."""
        stored_participant = self._owned_participant(
            owner_person_id=owner_person_id, participant_id=participant_id
        )
        if stored_participant is None:
            return None
        del self.participants[participant_id]
        return DeletedParticipant(participant_id=participant_id)

    def upsert_participant_photo(
        self, *, owner_person_id: UUID, participant_id: UUID, photo_bytes: bytes
    ) -> Participant | None:
        """Keep the bytes of a contact of the owner and return it with a photo time, or return None."""
        stored_participant = self._owned_participant(
            owner_person_id=owner_person_id, participant_id=participant_id
        )
        if stored_participant is None:
            return None
        self.stored_photo_bytes[participant_id] = photo_bytes
        participant_with_photo = stored_participant.model_copy(
            update={"photo_updated_at": SAVED_AT}
        )
        self.participants[participant_id] = participant_with_photo
        return participant_with_photo

    def delete_participant_photo(
        self, *, owner_person_id: UUID, participant_id: UUID
    ) -> Participant | None:
        """Forget the bytes of a contact of the owner and return it without a photo time, or return None."""
        stored_participant = self._owned_participant(
            owner_person_id=owner_person_id, participant_id=participant_id
        )
        if stored_participant is None:
            return None
        self.stored_photo_bytes.pop(participant_id, None)
        participant_without_photo = stored_participant.model_copy(
            update={"photo_updated_at": None}
        )
        self.participants[participant_id] = participant_without_photo
        return participant_without_photo

    def get_participant_photo(self, *, participant_id: UUID) -> ParticipantPhoto | None:
        """Return the kept bytes of any contact, whoever owns it, or None when there are none."""
        photo_bytes = self.stored_photo_bytes.get(participant_id)
        if photo_bytes is None:
            return None
        return ParticipantPhoto(photo_bytes=photo_bytes)


@pytest.fixture(name="participant_db")
def participant_db_fixture() -> ParticipantDb:
    """Return an empty fake database."""
    return ParticipantDb()


@pytest.fixture(name="participant_service")
def participant_service_fixture(participant_db: ParticipantDb) -> ParticipantService:
    """Return the service over the fake database."""
    return ParticipantService(db_service=cast(DbService, participant_db))


def create_maya(*, participant_service: ParticipantService, owner_person_id: UUID = OWNER_PERSON_ID) -> Participant:
    """Save a contact named Maya with an email and notes, owned by `owner_person_id`."""
    return participant_service.create_participant(
        owner_person_id=owner_person_id,
        participant_entry=ParticipantEntry(
            first_name="Maya",
            notes_json=EDITOR_STATE,
            notes_text="Allergic to latex",
            contact_channels=[
                ContactChannelEntry(channel_type="email", contact_address="maya@x.com")
            ],
        ),
    )


def test_a_person_with_no_contacts_lists_nothing(participant_service: ParticipantService) -> None:
    """The Contacts page shows its empty state from an empty list, not an error."""
    assert participant_service.list_participants(owner_person_id=OWNER_PERSON_ID) == []


def test_a_created_contact_keeps_its_names_notes_and_channels(
    participant_service: ParticipantService,
) -> None:
    """What the form saved is what the next read returns."""
    created_participant = create_maya(participant_service=participant_service)

    read_participant = participant_service.get_participant(
        owner_person_id=OWNER_PERSON_ID, participant_id=created_participant.participant_id
    )

    assert read_participant.first_name == "Maya"
    assert read_participant.notes_json == EDITOR_STATE
    assert read_participant.notes_text == "Allergic to latex"
    assert [channel.contact_address for channel in read_participant.contact_channels] == ["maya@x.com"]
    assert read_participant.is_archived is False


def test_contacts_are_private_to_their_owner(participant_service: ParticipantService) -> None:
    """Another person's list does not show the contact, and reading it by id is a not-found."""
    created_participant = create_maya(participant_service=participant_service)

    assert participant_service.list_participants(owner_person_id=OTHER_PERSON_ID) == []
    with pytest.raises(ParticipantNotFound):
        participant_service.get_participant(
            owner_person_id=OTHER_PERSON_ID, participant_id=created_participant.participant_id
        )


def test_creating_a_contact_for_an_unknown_person_is_reported(
    participant_service: ParticipantService,
) -> None:
    """A stale profile id cannot create contacts under a person who is gone."""
    with pytest.raises(PersonNotFound):
        create_maya(participant_service=participant_service, owner_person_id=uuid4())


def test_an_update_replaces_the_whole_channel_list(participant_service: ParticipantService) -> None:
    """Saving the form with a different channel list leaves only the new list."""
    created_participant = create_maya(participant_service=participant_service)

    updated_participant = participant_service.update_participant(
        owner_person_id=OWNER_PERSON_ID,
        participant_id=created_participant.participant_id,
        participant_entry=ParticipantEntry(
            first_name="Maya",
            last_name="Lin",
            contact_channels=[
                ContactChannelEntry(channel_type="instagram", contact_address="maya.shoots")
            ],
        ),
    )

    assert updated_participant.last_name == "Lin"
    assert updated_participant.notes_json is None
    assert [channel.contact_address for channel in updated_participant.contact_channels] == ["maya.shoots"]


def test_updating_another_persons_contact_is_a_not_found(
    participant_service: ParticipantService,
) -> None:
    """A person cannot overwrite a contact they do not own."""
    created_participant = create_maya(participant_service=participant_service)

    with pytest.raises(ParticipantNotFound):
        participant_service.update_participant(
            owner_person_id=OTHER_PERSON_ID,
            participant_id=created_participant.participant_id,
            participant_entry=ParticipantEntry(first_name="Hijacked"),
        )


def test_archiving_and_unarchiving_change_only_the_flag(
    participant_service: ParticipantService,
) -> None:
    """Archive hides the contact from the picker; Unarchive brings it back with its data intact."""
    created_participant = create_maya(participant_service=participant_service)

    archived_participant = participant_service.set_participant_archived(
        owner_person_id=OWNER_PERSON_ID,
        participant_id=created_participant.participant_id,
        is_archived=True,
    )
    restored_participant = participant_service.set_participant_archived(
        owner_person_id=OWNER_PERSON_ID,
        participant_id=created_participant.participant_id,
        is_archived=False,
    )

    assert archived_participant.is_archived is True
    assert archived_participant.first_name == "Maya"
    assert restored_participant.is_archived is False


def test_an_archived_contact_is_still_listed(participant_service: ParticipantService) -> None:
    """The list includes archived contacts, because the Contacts page shows them behind a switch."""
    created_participant = create_maya(participant_service=participant_service)
    participant_service.set_participant_archived(
        owner_person_id=OWNER_PERSON_ID,
        participant_id=created_participant.participant_id,
        is_archived=True,
    )

    listed_participants = participant_service.list_participants(owner_person_id=OWNER_PERSON_ID)

    assert [participant.is_archived for participant in listed_participants] == [True]


def test_deleting_removes_the_contact(participant_service: ParticipantService) -> None:
    """A deleted contact is gone from the list and cannot be read."""
    created_participant = create_maya(participant_service=participant_service)

    participant_service.delete_participant(
        owner_person_id=OWNER_PERSON_ID, participant_id=created_participant.participant_id
    )

    assert participant_service.list_participants(owner_person_id=OWNER_PERSON_ID) == []
    with pytest.raises(ParticipantNotFound):
        participant_service.get_participant(
            owner_person_id=OWNER_PERSON_ID, participant_id=created_participant.participant_id
        )


def test_deleting_another_persons_contact_is_a_not_found(
    participant_service: ParticipantService, participant_db: ParticipantDb
) -> None:
    """A person cannot delete a contact they do not own, and the contact survives."""
    created_participant = create_maya(participant_service=participant_service)

    with pytest.raises(ParticipantNotFound):
        participant_service.delete_participant(
            owner_person_id=OTHER_PERSON_ID, participant_id=created_participant.participant_id
        )

    assert created_participant.participant_id in participant_db.participants


def build_png_bytes(*, width_px: int, height_px: int) -> bytes:
    """Build a solid-color PNG of the given size, standing in for an uploaded file."""
    image_buffer = io.BytesIO()
    Image.new(mode="RGB", size=(width_px, height_px), color=(200, 120, 40)).save(
        fp=image_buffer, format="PNG"
    )
    return image_buffer.getvalue()


def test_a_stored_photo_is_a_square_jpeg_and_gives_the_contact_a_photo_url(
    participant_service: ParticipantService, participant_db: ParticipantDb
) -> None:
    """A wide upload is cropped before it is stored, so every avatar gets the same small square."""
    maya = create_maya(participant_service=participant_service)

    maya_with_photo = participant_service.store_participant_photo(
        owner_person_id=OWNER_PERSON_ID,
        participant_id=maya.participant_id,
        uploaded_image_bytes=build_png_bytes(width_px=1200, height_px=600),
    )

    stored_photo = Image.open(fp=io.BytesIO(participant_db.stored_photo_bytes[maya.participant_id]))
    assert stored_photo.format == "JPEG"
    assert stored_photo.size == (PERSON_PHOTO_SIDE_PX, PERSON_PHOTO_SIDE_PX)
    assert maya.photo_url is None
    assert maya_with_photo.photo_url is not None


def test_a_file_that_is_not_an_image_is_refused_and_not_stored(
    participant_service: ParticipantService, participant_db: ParticipantDb
) -> None:
    """A text file renamed to `.jpg` raises `UnreadableImage` and leaves the contact as it was."""
    maya = create_maya(participant_service=participant_service)

    with pytest.raises(UnreadableImage):
        participant_service.store_participant_photo(
            owner_person_id=OWNER_PERSON_ID,
            participant_id=maya.participant_id,
            uploaded_image_bytes=b"not an image",
        )

    assert participant_db.stored_photo_bytes == {}


def test_storing_a_photo_on_another_persons_contact_is_a_not_found(
    participant_service: ParticipantService, participant_db: ParticipantDb
) -> None:
    """A person cannot give a photo to a contact they do not own."""
    maya = create_maya(participant_service=participant_service)

    with pytest.raises(ParticipantNotFound):
        participant_service.store_participant_photo(
            owner_person_id=OTHER_PERSON_ID,
            participant_id=maya.participant_id,
            uploaded_image_bytes=build_png_bytes(width_px=64, height_px=64),
        )

    assert participant_db.stored_photo_bytes == {}


def test_removing_a_photo_clears_the_photo_url_and_the_bytes(
    participant_service: ParticipantService, participant_db: ParticipantDb
) -> None:
    """After Remove photo the contact shows initials and the photo route has nothing to send."""
    maya = create_maya(participant_service=participant_service)
    participant_service.store_participant_photo(
        owner_person_id=OWNER_PERSON_ID,
        participant_id=maya.participant_id,
        uploaded_image_bytes=build_png_bytes(width_px=64, height_px=64),
    )

    maya_without_photo = participant_service.remove_participant_photo(
        owner_person_id=OWNER_PERSON_ID, participant_id=maya.participant_id
    )

    assert maya_without_photo.photo_url is None
    assert participant_service.get_participant_photo(participant_id=maya.participant_id) is None
    assert participant_db.stored_photo_bytes == {}


def test_removing_the_photo_of_another_persons_contact_is_a_not_found(
    participant_service: ParticipantService,
) -> None:
    """A person cannot clear a photo of a contact they do not own."""
    maya = create_maya(participant_service=participant_service)

    with pytest.raises(ParticipantNotFound):
        participant_service.remove_participant_photo(
            owner_person_id=OTHER_PERSON_ID, participant_id=maya.participant_id
        )
