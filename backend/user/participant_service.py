"""Own a person's contact list: list, read, create, change, archive, and delete participants, and store their avatar photos.

`ParticipantService` is the one owner of `planner.participant`. A participant
is someone a photographer may put on a shoot, such as a model, a client, or an
assistant. Each participant belongs to one app user (`owner_person_id`), and
every method takes that owner's id and passes it to the stored function, so a
person only ever reads or changes their own contacts. A contact id that belongs
to another person is reported as missing, the same as an id that does not exist.

A participant's ways to be reached are rows of `planner.contact_channel`,
which an app user's settings page also writes. The two never share a row: a
channel belongs to one participant or to one person. `ParticipantService`
writes only the participant rows, replacing the whole list each time the contact
is saved, and `UserService` writes only the person rows.

A contact's avatar photo is two columns of the same row (`photo_bytes` and
`photo_updated_at`). `ParticipantService` crops each upload to a square JPEG
with the helper a person's profile photo uses, stores it, and is the only code
that calls `planner.get_participant_photo`, so the bytes are read only when a
browser shows the avatar.

Which plans a participant is on is `PlanParticipantService`'s job.
"""

from uuid import UUID

from psycopg.types.json import Jsonb

from backend.bin.db_service import DbService
from backend.schemas.participant_models import (
    DeletedParticipant,
    Participant,
    ParticipantEntry,
    ParticipantPhoto,
)
from backend.user.person_photo_image import crop_to_centered_square_jpeg
from backend.user.user_service import PersonNotFound


def build_participant_field_parameters(
    *, participant_entry: ParticipantEntry
) -> dict[str, object]:
    """Build the stored function parameters that hold the contact's own fields.

    The stored functions `insert_participant` and `update_participant` take
    the same names, notes, and channel list, so both build their parameters
    here. The notes and the channel list are sent as JSON, so they are
    wrapped in `Jsonb` for the database driver.

    Args:
        participant_entry: The form the person filled in.

    Returns:
        The stored function parameters, keyed by their `_` names.
    """
    notes_json = None
    if participant_entry.notes_json is not None:
        notes_json = Jsonb(obj=participant_entry.notes_json)
    channel_entries = [
        {
            "channel_type": contact_channel.channel_type,
            "contact_address": contact_channel.contact_address,
        }
        for contact_channel in participant_entry.contact_channels
    ]
    return {
        "_first_name": participant_entry.first_name,
        "_last_name": participant_entry.last_name,
        "_display_name": participant_entry.display_name,
        "_notes_json": notes_json,
        "_notes_text": participant_entry.notes_text,
        "_contact_channels": Jsonb(obj=channel_entries),
    }


class ParticipantNotFound(Exception):
    """Raised when the person has no contact with the requested id.

    A contact that belongs to another person raises this too, so a request
    cannot learn whether that id exists.
    """


class ParticipantService:
    """Read and change the contacts of one person.

    The class is built once in `main.py` with the database connection, and
    the tests replace the connection with a fake.
    """

    def __init__(self, *, db_service: DbService) -> None:
        """Keep the connection the methods call through.

        Args:
            db_service: Runs the `planner.*participant*` stored functions.
        """
        self._db_service = db_service

    def list_participants(self, *, owner_person_id: UUID) -> list[Participant]:
        """Return every contact the person saved, archived ones included.

        The Contacts page hides the archived ones behind a switch, and the
        People tab's picker leaves them out, so this returns all of them and
        lets each screen choose.

        Args:
            owner_person_id: The person whose contact list is read.

        Returns:
            The contacts, oldest first. Empty when the person saved none.
        """
        return self._db_service.call_sp_many(
            sp_name="planner.list_participants",
            parameters={"_owner_person_id": owner_person_id},
            row_model=Participant,
        )

    def get_participant(self, *, owner_person_id: UUID, participant_id: UUID) -> Participant:
        """Return one contact of the person.

        Args:
            owner_person_id: The person who owns the contact.
            participant_id: The contact to read.

        Returns:
            The stored contact with its ways to be reached.

        Raises:
            ParticipantNotFound: The person has no contact with this id.
        """
        stored_participant = self._db_service.call_sp_one_or_none(
            sp_name="planner.get_participant",
            parameters={
                "_owner_person_id": owner_person_id,
                "_participant_id": participant_id,
            },
            row_model=Participant,
        )
        if stored_participant is None:
            raise ParticipantNotFound
        return stored_participant

    def create_participant(
        self, *, owner_person_id: UUID, participant_entry: ParticipantEntry
    ) -> Participant:
        """Save a new contact with its names, notes, and ways to be reached.

        `participant_entry` has already been checked, so the contact has a
        first or last name and each address is in its stored form.

        Args:
            owner_person_id: The person whose contact list gets the contact.
            participant_entry: The form the person filled in.

        Returns:
            The stored contact with the id the database generated.

        Raises:
            PersonNotFound: No person has the owner id.
        """
        created_participant = self._db_service.call_sp_one_or_none(
            sp_name="planner.insert_participant",
            parameters={
                "_owner_person_id": owner_person_id,
                **build_participant_field_parameters(participant_entry=participant_entry),
            },
            row_model=Participant,
        )
        # The stored function returns no row only when the owner is not in planner.person.
        if created_participant is None:
            raise PersonNotFound
        return created_participant

    def update_participant(
        self,
        *,
        owner_person_id: UUID,
        participant_id: UUID,
        participant_entry: ParticipantEntry,
    ) -> Participant:
        """Replace a contact's names, notes, and ways to be reached.

        The whole form is replaced, because the Edit contact form sends every
        field. The archive flag is not part of the form; `set_participant_archived`
        changes it.

        Args:
            owner_person_id: The person who owns the contact.
            participant_id: The contact to change.
            participant_entry: The form the person filled in.

        Returns:
            The contact as stored after the change.

        Raises:
            ParticipantNotFound: The person has no contact with this id.
        """
        updated_participant = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_participant",
            parameters={
                "_owner_person_id": owner_person_id,
                "_participant_id": participant_id,
                **build_participant_field_parameters(participant_entry=participant_entry),
            },
            row_model=Participant,
        )
        if updated_participant is None:
            raise ParticipantNotFound
        return updated_participant

    def set_participant_archived(
        self, *, owner_person_id: UUID, participant_id: UUID, is_archived: bool
    ) -> Participant:
        """Archive a contact, or put an archived one back.

        An archived contact is no longer offered when the person adds someone
        to a plan, but it stays on the plans it is already on.

        Args:
            owner_person_id: The person who owns the contact.
            participant_id: The contact to change.
            is_archived: True to archive it, false to unarchive it.

        Returns:
            The contact after the change.

        Raises:
            ParticipantNotFound: The person has no contact with this id.
        """
        changed_participant = self._db_service.call_sp_one_or_none(
            sp_name="planner.set_participant_archived",
            parameters={
                "_owner_person_id": owner_person_id,
                "_participant_id": participant_id,
                "_is_archived": is_archived,
            },
            row_model=Participant,
        )
        if changed_participant is None:
            raise ParticipantNotFound
        return changed_participant

    def delete_participant(self, *, owner_person_id: UUID, participant_id: UUID) -> None:
        """Delete a contact, its ways to be reached, and its place on every plan.

        The stored function returns the id of the row it deleted, so an id that
        matched nothing is told apart from a real delete.

        Args:
            owner_person_id: The person who owns the contact.
            participant_id: The contact to delete.

        Raises:
            ParticipantNotFound: The person has no contact with this id.
        """
        deleted_participant = self._db_service.call_sp_one_or_none(
            sp_name="planner.delete_participant",
            parameters={
                "_owner_person_id": owner_person_id,
                "_participant_id": participant_id,
            },
            row_model=DeletedParticipant,
        )
        if deleted_participant is None:
            raise ParticipantNotFound

    def store_participant_photo(
        self, *, owner_person_id: UUID, participant_id: UUID, uploaded_image_bytes: bytes
    ) -> Participant:
        """Crop an uploaded photo to a square JPEG and save it as the contact's avatar.

        The upload is cropped before it is stored, so the column only ever
        holds the small square JPEG that every avatar shows, never the
        original file of several megabytes. A second upload replaces the
        first.

        Args:
            owner_person_id: The person who owns the contact.
            participant_id: The contact whose photo is saved.
            uploaded_image_bytes: The file the browser uploaded.

        Returns:
            The contact with the new `photo_url`, so the form can update
            every avatar without loading the contact again.

        Raises:
            UnreadableImage: The file is not an image Pillow can open.
            ParticipantNotFound: The person has no contact with this id.
        """
        square_jpeg_bytes = crop_to_centered_square_jpeg(
            uploaded_image_bytes=uploaded_image_bytes
        )
        participant_with_photo = self._db_service.call_sp_one_or_none(
            sp_name="planner.upsert_participant_photo",
            parameters={
                "_owner_person_id": owner_person_id,
                "_participant_id": participant_id,
                "_photo_bytes": square_jpeg_bytes,
            },
            row_model=Participant,
        )
        if participant_with_photo is None:
            raise ParticipantNotFound
        return participant_with_photo

    def remove_participant_photo(
        self, *, owner_person_id: UUID, participant_id: UUID
    ) -> Participant:
        """Delete the contact's photo so every avatar goes back to their initials.

        A contact that has no photo is returned unchanged instead of raising,
        because the result the form wants (no photo) is already true.

        Args:
            owner_person_id: The person who owns the contact.
            participant_id: The contact whose photo is removed.

        Returns:
            The contact with `photo_url` set to None.

        Raises:
            ParticipantNotFound: The person has no contact with this id.
        """
        participant_without_photo = self._db_service.call_sp_one_or_none(
            sp_name="planner.delete_participant_photo",
            parameters={
                "_owner_person_id": owner_person_id,
                "_participant_id": participant_id,
            },
            row_model=Participant,
        )
        if participant_without_photo is None:
            raise ParticipantNotFound
        return participant_without_photo

    def get_participant_photo(self, *, participant_id: UUID) -> ParticipantPhoto | None:
        """Return the contact's stored photo by calling `planner.get_participant_photo`.

        This is the only method that reads the image bytes, and only the
        photo route calls it, so a contact lookup never carries the photo. It
        takes no owner, because an `<img>` tag cannot send the `X-Person-Id`
        header.

        Args:
            participant_id: The contact whose photo the browser asked for.

        Returns:
            The photo, or None when the contact has no photo or the id is unknown.
        """
        return self._db_service.call_sp_one_or_none(
            sp_name="planner.get_participant_photo",
            parameters={"_participant_id": participant_id},
            row_model=ParticipantPhoto,
        )
