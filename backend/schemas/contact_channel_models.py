"""Shared models for the ways a person can be reached: email, phone, website, and social media.

`ContactChannelEntry` is what a person types on the personal settings page,
or in a participant's form, when they add or edit a contact channel, and it
checks and cleans the address as the request comes in. `ContactChannel` is
one stored row of `planner.contact_channel`. The cleanup rules live on the
model, not in a route or a service, because the unique keys on
`(person_id, contact_address)` and `(participant_id, contact_address)` only
stop a duplicate when every caller stores an address in the same form: an
email in lowercase, a phone number in E.164 form, and a handle without a
leading `@`.
"""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

import phonenumbers
from email_validator import EmailNotValidError, validate_email
from pydantic import BaseModel, StringConstraints, ValidationInfo, field_validator
from pydantic_core import PydanticCustomError

# The kinds of address a person can add. The database check
# `ck_contact_channel_channel_type` allows the same list, and the frontend
# has one label and one icon for each word.
ContactChannelType = Literal[
    "email",
    "phone",
    "mobile",
    "whatsapp",
    "signal",
    "website",
    "instagram",
    "threads",
    "tiktok",
    "x",
    "bluesky",
    "facebook",
    "linkedin",
    "youtube",
    "vimeo",
    "behance",
    "flickr",
    "five_hundred_px",
    "vsco",
    "pinterest",
    "snapchat",
    "telegram",
]

# The types whose address is a phone number. WhatsApp and Signal accounts are
# found by phone number, so they are checked the same way as a phone.
PHONE_NUMBER_CHANNEL_TYPES: frozenset[ContactChannelType] = frozenset(
    {"phone", "mobile", "whatsapp", "signal"}
)

# The types whose address is a social media handle. A handle is free text the
# person is trusted to type correctly; only a leading `@` is removed.
SOCIAL_HANDLE_CHANNEL_TYPES: frozenset[ContactChannelType] = frozenset(
    {
        "instagram",
        "threads",
        "tiktok",
        "x",
        "bluesky",
        "facebook",
        "linkedin",
        "youtube",
        "vimeo",
        "behance",
        "flickr",
        "five_hundred_px",
        "vsco",
        "pinterest",
        "snapchat",
        "telegram",
    }
)

# The longest address `planner.contact_channel.contact_address` holds.
MAX_CONTACT_ADDRESS_LENGTH = 512


def normalize_email_address(*, email_address: str) -> str:
    """Check that the text is an email address and return it in lowercase.

    `email_validator` checks the shape of the address, such as exactly one
    `@` and a domain with a dot. It does not look the domain up, because a
    settings page should not wait on the network. The whole address is
    lowercased, so `Alex@X.com` and `alex@x.com` are one value to the
    unique key.

    Raises:
        PydanticCustomError: The text is not an email address. The message
            comes from `email_validator` and says what is wrong.
    """
    try:
        validated_email = validate_email(email_address, check_deliverability=False)
    except EmailNotValidError as email_error:
        raise PydanticCustomError("invalid_email_address", str(email_error)) from None
    return validated_email.normalized.lower()


def normalize_phone_number(*, phone_number: str) -> str:
    """Check that the text is a real phone number and return it in E.164 form.

    E.164 is the international phone number format: `+`, the country code,
    then the number, with no spaces, such as `+13055551234`. The
    `phonenumbers` library reads the number in whatever form it was typed,
    such as `+1 (305) 555-1234`, and checks it against the numbering plan of
    its country. The number must start with `+` and its country code,
    because the app does not know which country a number without one
    belongs to.

    Raises:
        PydanticCustomError: The text has no country code, cannot be read as
            a number, or is not a valid number in its country.
    """
    try:
        parsed_phone_number = phonenumbers.parse(number=phone_number, region=None)
    except phonenumbers.NumberParseException:
        raise PydanticCustomError(
            "invalid_phone_number",
            "Enter the phone number with its country code, starting with +, such as +1 305 555 1234.",
        ) from None
    if not phonenumbers.is_valid_number(parsed_phone_number):
        raise PydanticCustomError(
            "invalid_phone_number",
            "That is not a valid phone number for its country code.",
        )
    return phonenumbers.format_number(
        numobj=parsed_phone_number, num_format=phonenumbers.PhoneNumberFormat.E164
    )


def remove_leading_at_signs(*, social_handle: str) -> str:
    """Return the handle without the `@` people often type in front of it.

    Handles are stored without `@`, so `@maya.shoots` and `maya.shoots` are
    one value to the unique key and the page can add the `@` back when it
    shows the handle.

    Raises:
        PydanticCustomError: Nothing is left once the `@` is removed.
    """
    handle_without_at_sign = social_handle.lstrip("@").strip()
    if handle_without_at_sign == "":
        raise PydanticCustomError("empty_social_handle", "Enter the handle after the @.")
    return handle_without_at_sign


class ContactChannelEntry(BaseModel):
    """The contact channel a person typed when adding or editing one on the personal settings page.

    FastAPI builds this model from the JSON body of
    `POST /api/people/{person_id}/contact-channels` and of `PUT` on one
    channel, so a bad address is refused with a 422 before any service runs,
    and `UserService` only ever receives an address in its stored form.
    Websites are kept as typed.

    Attributes:
        channel_type: Which kind of address `contact_address` is.
        contact_address: The address, trimmed and in its stored form for its
            type: a lowercase email, an E.164 phone number, or a handle
            without a leading `@`.
    """

    channel_type: ContactChannelType
    contact_address: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=MAX_CONTACT_ADDRESS_LENGTH
        ),
    ]

    @field_validator("contact_address")
    @classmethod
    def normalize_contact_address_for_channel_type(
        cls, contact_address: str, validation_info: ValidationInfo
    ) -> str:
        """Check the address with the rule of its channel type and return its stored form.

        `channel_type` is declared before `contact_address`, so it is already
        checked when this runs. When it is missing from `validation_info.data`,
        the type itself was refused and that error is reported instead, so
        the address is returned unchanged.

        Args:
            contact_address: The trimmed address the person typed.
            validation_info: The fields Pydantic has already checked.

        Returns:
            The address in its stored form.
        """
        channel_type = validation_info.data.get("channel_type")
        if channel_type == "email":
            return normalize_email_address(email_address=contact_address)
        if channel_type in PHONE_NUMBER_CHANNEL_TYPES:
            return normalize_phone_number(phone_number=contact_address)
        if channel_type in SOCIAL_HANDLE_CHANNEL_TYPES:
            return remove_leading_at_signs(social_handle=contact_address)
        return contact_address


class ContactChannel(BaseModel):
    """One row of `planner.contact_channel`: one way a person or a participant can be reached.

    A channel belongs to exactly one owner, and the database check
    `ck_contact_channel_exactly_one_owner` enforces it: an app user (a
    `planner.person`, from the personal settings page) or a participant (a
    contact in someone's contact list). So exactly one of `person_id` and
    `participant_id` is set.

    Attributes:
        contact_channel_id: The id the database generated. The page sends it
            back to edit or delete this channel.
        person_id: The person the channel belongs to, or None when it belongs
            to a participant.
        participant_id: The participant the channel belongs to, or None when
            it belongs to a person.
        channel_type: Which kind of address `contact_address` is. The page
            picks the label and the icon from it.
        contact_address: The address in its stored form.
        created_at: When the channel was added. The list is ordered by it.
    """

    contact_channel_id: UUID
    person_id: UUID | None = None
    participant_id: UUID | None = None
    channel_type: ContactChannelType
    contact_address: str
    created_at: datetime
