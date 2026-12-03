"""Checks the rules `ParticipantEntry`, `AddPlanParticipantEntry`, `AddPlanParticipantsEntry`, and `PlanRoleEntry` enforce, and the photo URL of `Participant`.

The database refuses the same values, but only with an error the screen
cannot show. These tests pin that the request models refuse them first, with a
reason, so the Contacts page and the People tab get a 422 they can display.
"""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from backend.schemas.participant_models import (
    AddPlanParticipantEntry,
    AddPlanParticipantsEntry,
    Participant,
    ParticipantEntry,
    PlanRoleEntry,
)

EDITOR_STATE: dict[str, Any] = {"root": {"children": [], "type": "root"}}
PARTICIPANT_ID = "00000000-0000-0000-0000-0000000000d1"


def test_a_first_name_alone_is_enough() -> None:
    """A contact needs only a first name or only a last name."""
    assert ParticipantEntry(first_name="Maya").last_name is None
    assert ParticipantEntry(last_name="Lin").first_name is None


def test_a_display_name_alone_is_refused() -> None:
    """A nickname alone does not say who the person is, so it does not count as a name."""
    with pytest.raises(ValidationError, match="Enter a first name or a last name"):
        ParticipantEntry(display_name="MJ")


def test_blank_names_become_none_and_names_are_trimmed() -> None:
    """A form field of spaces is stored as no name, and typed spaces around a name are dropped."""
    participant_entry = ParticipantEntry(
        first_name="  Maya ", last_name="   ", display_name=""
    )

    assert participant_entry.first_name == "Maya"
    assert participant_entry.last_name is None
    assert participant_entry.display_name is None


def test_a_name_over_100_characters_is_refused() -> None:
    """The cap matches `ck_participant_first_name` in the database."""
    with pytest.raises(ValidationError):
        ParticipantEntry(first_name="x" * 101)


def test_the_same_address_twice_is_refused() -> None:
    """Two spellings of one address are one address, because each is cleaned before the comparison."""
    with pytest.raises(ValidationError, match="listed twice"):
        ParticipantEntry(
            first_name="Maya",
            contact_channels=[
                {"channel_type": "email", "contact_address": "Maya@x.com"},
                {"channel_type": "email", "contact_address": "maya@x.com"},
            ],
        )


def test_the_same_address_under_two_channel_types_is_refused() -> None:
    """The unique key is on the address alone, so one number cannot be both a phone and a WhatsApp channel."""
    with pytest.raises(ValidationError, match="listed twice"):
        ParticipantEntry(
            first_name="Maya",
            contact_channels=[
                {"channel_type": "phone", "contact_address": "+13055551234"},
                {"channel_type": "whatsapp", "contact_address": "+13055551234"},
            ],
        )


def test_more_than_twenty_channels_are_refused() -> None:
    """A contact has a reasonable number of ways to be reached."""
    channel_entries = [
        {"channel_type": "instagram", "contact_address": f"handle{number}"}
        for number in range(21)
    ]

    with pytest.raises(ValidationError):
        ParticipantEntry(first_name="Maya", contact_channels=channel_entries)


def test_notes_without_a_root_are_refused() -> None:
    """Notes that are not an editor state would be stored and then fail to open."""
    with pytest.raises(ValidationError, match="root"):
        ParticipantEntry(first_name="Maya", notes_json={"children": []})


def test_notes_with_a_root_are_kept() -> None:
    """The editor's saved state passes through unchanged."""
    participant_entry = ParticipantEntry(
        first_name="Maya", notes_json=EDITOR_STATE, notes_text="Allergic to latex"
    )

    assert participant_entry.notes_json == EDITOR_STATE
    assert participant_entry.notes_text == "Allergic to latex"


def test_notes_text_over_the_cap_is_refused() -> None:
    """The cap matches `ck_participant_notes_text_length` in the database."""
    with pytest.raises(ValidationError):
        ParticipantEntry(first_name="Maya", notes_text="x" * 10001)


def test_a_role_is_trimmed() -> None:
    """A role typed with spaces around it is stored trimmed."""
    assert PlanRoleEntry(plan_role="  Stylist / HMUA ").plan_role == "Stylist / HMUA"


@pytest.mark.parametrize(argnames="blank_role", argvalues=["", "   "])
def test_a_blank_role_is_refused(blank_role: str) -> None:
    """A person on a shoot needs a role."""
    with pytest.raises(ValidationError):
        AddPlanParticipantEntry(participant_id=PARTICIPANT_ID, plan_role=blank_role)


def test_a_role_over_100_characters_is_refused() -> None:
    """The cap matches the `VARCHAR(100)` column in the database."""
    with pytest.raises(ValidationError):
        PlanRoleEntry(plan_role="x" * 101)


def test_a_role_of_exactly_100_characters_is_accepted() -> None:
    """The cap is inclusive."""
    assert len(PlanRoleEntry(plan_role="x" * 100).plan_role) == 100


def test_the_name_message_has_no_value_error_prefix() -> None:
    """The form shows the API's sentence as it is, so it must not start with "Value error"."""
    with pytest.raises(ValidationError) as validation_error:
        ParticipantEntry(display_name="MJ")

    assert validation_error.value.errors()[0]["msg"] == "Enter a first name or a last name."


def test_a_list_of_contacts_keeps_its_order() -> None:
    """The People tab lists the people in the order they were entered."""
    first_id, second_id = uuid4(), uuid4()

    entry = AddPlanParticipantsEntry(
        participants=[
            AddPlanParticipantEntry(participant_id=first_id, plan_role="Model"),
            AddPlanParticipantEntry(participant_id=second_id, plan_role="HMUA"),
        ]
    )

    assert [participant.participant_id for participant in entry.participants] == [first_id, second_id]


def test_an_empty_list_of_contacts_is_refused() -> None:
    """A request that adds nobody is a mistake, not an add."""
    with pytest.raises(ValidationError):
        AddPlanParticipantsEntry(participants=[])


def test_the_same_contact_twice_is_refused_with_a_plain_sentence() -> None:
    """A contact has one role on a plan, so the screen is told which rule it broke."""
    repeated_id = uuid4()

    with pytest.raises(ValidationError, match="The same contact is listed twice."):
        AddPlanParticipantsEntry(
            participants=[
                AddPlanParticipantEntry(participant_id=repeated_id, plan_role="Model"),
                AddPlanParticipantEntry(participant_id=repeated_id, plan_role="HMUA"),
            ]
        )


def build_participant(*, photo_updated_at: datetime | None) -> Participant:
    """Build a stored contact with or without a photo."""
    saved_at = datetime(year=2026, month=10, day=27, tzinfo=UTC)
    return Participant(
        participant_id=UUID(PARTICIPANT_ID),
        owner_person_id=uuid4(),
        first_name="Maya",
        created_at=saved_at,
        updated_at=saved_at,
        photo_updated_at=photo_updated_at,
    )


def test_a_contact_without_a_photo_has_no_photo_url() -> None:
    """The avatar shows initials when `photo_url` is null."""
    assert build_participant(photo_updated_at=None).photo_url is None


def test_the_photo_url_carries_the_upload_time_so_a_new_photo_is_not_cached() -> None:
    """The route is cached for a year, so a new upload must change the URL."""
    first_upload = datetime(year=2026, month=10, day=30, hour=9, tzinfo=UTC)
    second_upload = datetime(year=2026, month=10, day=30, hour=10, tzinfo=UTC)

    first_url = build_participant(photo_updated_at=first_upload).photo_url
    second_url = build_participant(photo_updated_at=second_upload).photo_url

    assert first_url == f"/api/participants/{PARTICIPANT_ID}/photo?v={int(first_upload.timestamp() * 1000)}"
    assert first_url != second_url
