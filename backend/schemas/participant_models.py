"""Shared models for participants and their place on a plan: the stored rows and the request bodies.

These are pure Pydantic models with no I/O. A participant is someone in a
photographer's contact list who can be on a shoot, such as a model, a client,
or an assistant (`planner.participant`). `Participant` is one stored contact
with its ways to be reached, and `PlanParticipant` is a contact together with
the role it has on one plan (`planner.plan_participant`). `ParticipantEntry`
is what the Contacts page sends when it saves the Add contact or Edit contact
form. `AddPlanParticipantsEntry` (a list of `AddPlanParticipantEntry`) and
`PlanRoleEntry` are what the People tab sends. The rules that hold for every
caller, such as "a contact needs a first or last name" and the length caps,
live on these models, so a route
answers 422 with a reason the screen can show before the database checks in
`R__planner.participant.sql` and `R__planner.plan_participant.sql` would
refuse the same value.
"""

from datetime import datetime
from typing import Annotated, Any, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    BeforeValidator,
    Field,
    StringConstraints,
    computed_field,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticCustomError

from backend.schemas.contact_channel_models import ContactChannel, ContactChannelEntry
from backend.schemas.editor_state_rules import require_editor_state_within_size

PARTICIPANT_NAME_MAX_CHARACTERS = 100
PARTICIPANT_NOTES_TEXT_MAX_CHARACTERS = 10000
PARTICIPANT_NOTES_JSON_MAX_CHARACTERS = 100000
MAX_CONTACT_CHANNELS_PER_PARTICIPANT = 20
PLAN_ROLE_MAX_CHARACTERS = 100


def trim_name_and_turn_blank_into_none(*, name: object) -> object:
    """Trim a name the person typed, and turn one with nothing in it into None.

    The database stores a missing name as null and refuses an empty or padded
    string (`ck_participant_first_name`), so the form's empty field and a field
    of spaces both have to become null before they get there.

    Args:
        name: The value in the request. Anything other than a string is
            returned unchanged, so Pydantic reports the wrong type itself.

    Returns:
        The trimmed name, or None when nothing is left after trimming.
    """
    if not isinstance(name, str):
        return name
    trimmed_name = name.strip()
    if trimmed_name == "":
        return None
    return trimmed_name


OptionalName = Annotated[
    Annotated[str, StringConstraints(max_length=PARTICIPANT_NAME_MAX_CHARACTERS)] | None,
    BeforeValidator(func=lambda name: trim_name_and_turn_blank_into_none(name=name)),
]

PlanRole = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=PLAN_ROLE_MAX_CHARACTERS
    ),
]


class Participant(BaseModel):
    """One row of `planner.participants`: one contact with its ways to be reached.

    Attributes:
        participant_id: The contact's id.
        owner_person_id: The app user whose contact list holds this contact.
        first_name: The first name, or None when the person did not give one.
        last_name: The last name, or None when the person did not give one.
            At least one of the two names is set.
        display_name: The name to show instead of the first and last name,
            such as a nickname, or None to show the first and last name.
        notes_json: The notes as the editor's saved state, or None when
            nothing was written.
        notes_text: The same notes as plain text. An empty string when
            nothing was written.
        is_archived: True after the owner archives the contact. An archived
            contact cannot be added to a plan, but stays on the plans it is
            already on.
        created_at: When the contact was saved.
        updated_at: When the contact was last saved or archived.
        contact_channels: The contact's emails, phone numbers, and social
            media handles, oldest first. Empty when it has none.
        plan_count: How many plans the contact is on. The delete
            confirmation uses it to say how many plans the person will leave.
        photo_updated_at: When the contact's avatar photo was last uploaded,
            or None when the contact has no photo.
        photo_url: The path the browser loads the avatar photo from, or None
            when the contact has no photo and the avatar shows initials.
    """

    participant_id: UUID
    owner_person_id: UUID
    first_name: str | None = None
    last_name: str | None = None
    display_name: str | None = None
    notes_json: dict[str, Any] | None = None
    notes_text: str = ""
    is_archived: bool = False
    created_at: datetime
    updated_at: datetime
    contact_channels: list[ContactChannel] = Field(default_factory=list)
    plan_count: int = 0
    photo_updated_at: datetime | None = None

    @computed_field
    @property
    def photo_url(self) -> str | None:
        """Build the path of `GET /api/participants/{participant_id}/photo` with the upload time in it.

        The photo route tells the browser to cache the image for a year, so
        the `v` query value is what makes a new upload load: it is the upload
        time in milliseconds, and it changes on every upload. The `/api`
        prefix is the one `backend/main.py` mounts every router under.
        """
        if self.photo_updated_at is None:
            return None
        photo_version_ms = int(self.photo_updated_at.timestamp() * 1000)
        return f"/api/participants/{self.participant_id}/photo?v={photo_version_ms}"


class ParticipantPhoto(BaseModel):
    """The row `planner.get_participant_photo` returns: a contact's avatar photo.

    Only `GET /api/participants/{participant_id}/photo` reads this model, so
    the image bytes leave the database only when a browser shows the photo.

    Attributes:
        photo_bytes: The photo as a square JPEG file.
    """

    photo_bytes: bytes


class PlanParticipant(Participant):
    """One row of `planner.plan_participants`: a contact and its place on one plan.

    It has every field of `Participant`, so the People tab and the PDF show a
    person's name, notes, and ways to be reached without a second request.
    `plan_count` is the count over all the contact's plans, not only this one.

    Attributes:
        plan_participant_id: The id of the contact's place on the plan. The
            tab sends it back to change the role or remove the person.
        plan_id: The plan the contact is on.
        plan_role: What the person does on this shoot, such as `Model`.
        added_to_plan_at: When the person was added to the plan. The tab
            lists people in this order.
        plan_participant_updated_at: When the row last changed, which today
            means the last change of the role. It is kept for the record and
            no screen shows it yet.
    """

    plan_participant_id: UUID
    plan_id: UUID
    plan_role: str
    added_to_plan_at: datetime
    plan_participant_updated_at: datetime


class DeletedParticipant(BaseModel):
    """The row `planner.delete_participant` returns: the id of the contact it deleted.

    The service only needs to know that a row was deleted, so the stored
    function returns no more than the id.

    Attributes:
        participant_id: The contact that was deleted.
    """

    participant_id: UUID


class AddedPlanParticipant(BaseModel):
    """The row `planner.insert_plan_participant` returns: the id of a place it added.

    The People tab loads the list again after an add, so the stored function
    returns no more than the ids.

    Attributes:
        plan_participant_id: The person's new place on the plan.
    """

    plan_participant_id: UUID


class RemovedPlanParticipant(BaseModel):
    """The row `planner.delete_plan_participant` returns: the id of the place it removed.

    The service only needs to know that a row was removed, so the stored
    function returns no more than the id.

    Attributes:
        plan_participant_id: The person's place on the plan that was removed.
    """

    plan_participant_id: UUID


class ParticipantEntry(BaseModel):
    """The body of the request that creates or replaces a contact.

    The Contacts page sends the whole form on every save, so a save replaces
    the contact's names, notes, and list of ways to be reached instead of
    merging a partial one. A blank name field arrives as an empty string and
    is stored as None.

    Attributes:
        first_name: The first name, trimmed, at most 100 characters.
        last_name: The last name, trimmed, at most 100 characters.
        display_name: The name to show instead, trimmed, at most 100
            characters. It does not count as a name for the rule below.
        notes_json: The notes as the editor's saved state with a `root` key,
            or None when nothing was written.
        notes_text: The same notes as plain text, at most 10,000 characters.
        contact_channels: The ways to reach the contact, each already in its
            stored form (a lowercase email, an E.164 phone number, a handle
            without `@`). At most 20, and no address twice.
    """

    first_name: OptionalName = None
    last_name: OptionalName = None
    display_name: OptionalName = None
    notes_json: dict[str, Any] | None = None
    notes_text: str = Field(default="", max_length=PARTICIPANT_NOTES_TEXT_MAX_CHARACTERS)
    contact_channels: list[ContactChannelEntry] = Field(
        default_factory=list, max_length=MAX_CONTACT_CHANNELS_PER_PARTICIPANT
    )

    @field_validator("notes_json")
    @classmethod
    def check_notes_json_is_an_editor_state(
        cls, notes_json: dict[str, Any] | None
    ) -> dict[str, Any] | None:
        """Accept no notes, or an editor state that has a `root` and fits the size cap.

        Args:
            notes_json: The editor state as sent, or None.

        Returns:
            The same value.

        Raises:
            ValueError: The state has no `root`, or its JSON text is longer
                than 100,000 characters.
        """
        if notes_json is None:
            return None
        return require_editor_state_within_size(
            editor_state=notes_json, max_characters=PARTICIPANT_NOTES_JSON_MAX_CHARACTERS
        )

    @model_validator(mode="after")
    def require_a_first_or_last_name(self) -> Self:
        """Refuse a contact with neither a first name nor a last name.

        A nickname alone does not say who the person is, so `display_name`
        does not count. The database refuses the same row with
        `ck_participant_has_first_or_last_name`.

        Returns:
            The same entry.

        Raises:
            PydanticCustomError: Both names are empty. The message has no
                "Value error" prefix, so the form can show it as it is.
        """
        if self.first_name is None and self.last_name is None:
            raise PydanticCustomError(
                "missing_participant_name", "Enter a first name or a last name."
            )
        return self

    @model_validator(mode="after")
    def refuse_an_address_listed_twice(self) -> Self:
        """Refuse a list that has the same address twice.

        The unique key `uq_contact_channel_participant_contact_address` would
        refuse the save with a database error. Checking here gives the form a
        sentence to show. Each address is already in its stored form, so two
        spellings of one address are equal here.

        Returns:
            The same entry.

        Raises:
            PydanticCustomError: Two channels have the same address. The
                message has no "Value error" prefix.
        """
        contact_addresses = [
            contact_channel.contact_address for contact_channel in self.contact_channels
        ]
        if len(set(contact_addresses)) != len(contact_addresses):
            raise PydanticCustomError(
                "repeated_contact_address", "The same address is listed twice."
            )
        return self


class ParticipantArchivedEntry(BaseModel):
    """The body of the request that archives or unarchives a contact.

    Attributes:
        is_archived: True to archive the contact, false to put it back.
    """

    is_archived: bool


class AddPlanParticipantEntry(BaseModel):
    """The body of the request that puts a contact on a plan.

    Attributes:
        participant_id: The contact to add. It must belong to the person
            making the request and must not be archived.
        plan_role: What the person does on this shoot, trimmed, 1 to 100
            characters. The tab suggests common roles, but any text is
            accepted.
    """

    participant_id: UUID
    plan_role: PlanRole


MAX_PLAN_PARTICIPANTS_PER_REQUEST = 100


class AddPlanParticipantsEntry(BaseModel):
    """The body of the request that puts several contacts on a plan at once.

    The People tab sends every complete row of its Add people form in one
    request, so the whole group is added together or not at all.

    Attributes:
        participants: One entry per person to add, in the order they are
            listed, 1 to `MAX_PLAN_PARTICIPANTS_PER_REQUEST` entries. A contact
            may appear only once.
    """

    participants: list[AddPlanParticipantEntry] = Field(
        min_length=1, max_length=MAX_PLAN_PARTICIPANTS_PER_REQUEST
    )

    @model_validator(mode="after")
    def refuse_a_contact_listed_twice(self) -> Self:
        """Refuse a list that has the same contact twice.

        The unique key `uq_plan_participant_plan_participant` would refuse the
        insert with a database error. A contact has one role on a plan, so two
        entries for the same contact have no right answer. Checking here gives
        the screen a sentence to show.

        Returns:
            The same entry.

        Raises:
            PydanticCustomError: Two entries have the same `participant_id`.
                The message has no "Value error" prefix.
        """
        participant_ids = [entry.participant_id for entry in self.participants]
        if len(set(participant_ids)) != len(participant_ids):
            raise PydanticCustomError(
                "repeated_plan_participant", "The same contact is listed twice."
            )
        return self


class PlanRoleEntry(BaseModel):
    """The body of the request that changes a person's role on a plan.

    Attributes:
        plan_role: The new role, trimmed, 1 to 100 characters.
    """

    plan_role: PlanRole
