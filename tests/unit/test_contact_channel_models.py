"""Checks how `ContactChannelEntry` checks and cleans each kind of contact address.

The unique key on `planner.contact_channel` only catches a duplicate when
every address is stored in one form, so these tests pin that form for each
kind of channel type.
"""

import pytest
from pydantic import ValidationError

from backend.schemas.contact_channel_models import ContactChannelEntry


@pytest.mark.parametrize(
    argnames=("channel_type", "typed_contact_address", "stored_contact_address"),
    argvalues=[
        ("email", "  Maya.Lin@Example.COM ", "maya.lin@example.com"),
        ("phone", "+1 (305) 555-1234", "+13055551234"),
        ("mobile", "+44 7911 123456", "+447911123456"),
        ("whatsapp", "+1-305-555-1234", "+13055551234"),
        ("signal", "+13055551234", "+13055551234"),
        ("instagram", "@maya.shoots", "maya.shoots"),
        ("x", "Maya_Lin", "Maya_Lin"),
        ("website", "https://maya.photo/Portfolio", "https://maya.photo/Portfolio"),
    ],
)
def test_entry_stores_each_address_in_the_form_of_its_type(
    channel_type: str, typed_contact_address: str, stored_contact_address: str
) -> None:
    """Emails are lowercased, phone numbers become E.164, handles lose the `@`, and websites stay as typed."""
    contact_channel_entry = ContactChannelEntry.model_validate(
        {"channel_type": channel_type, "contact_address": typed_contact_address}
    )

    assert contact_channel_entry.contact_address == stored_contact_address


@pytest.mark.parametrize(
    argnames=("channel_type", "typed_contact_address"),
    argvalues=[
        ("email", "maya.example.com"),
        ("phone", "305 555 1234"),
        ("mobile", "+1 555"),
        ("whatsapp", "call me"),
        ("instagram", "@"),
        ("website", "   "),
    ],
)
def test_entry_refuses_an_address_that_does_not_fit_its_type(
    channel_type: str, typed_contact_address: str
) -> None:
    """A bad email, a number without a country code or not valid in its country, or a blank handle is refused."""
    with pytest.raises(ValidationError):
        ContactChannelEntry.model_validate(
            {"channel_type": channel_type, "contact_address": typed_contact_address}
        )


def test_entry_explains_a_phone_number_without_a_country_code() -> None:
    """The message tells the person how to fix the number, without Pydantic's "Value error" prefix."""
    with pytest.raises(ValidationError) as raised_error:
        ContactChannelEntry.model_validate(
            {"channel_type": "phone", "contact_address": "305 555 1234"}
        )

    assert raised_error.value.errors()[0]["msg"].startswith(
        "Enter the phone number with its country code"
    )
