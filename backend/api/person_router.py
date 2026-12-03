"""HTTP routes for the people who can use the app.

The home page calls `GET /api/people` to decide between the profile picker
and the create-profile screen, onboarding calls `POST /api/people` once at
its last step, the app calls `GET /api/people/{person_id}` to show the
chosen profile, and the settings page calls `PUT /api/people/{person_id}`
to save it. The settings page uploads a profile photo with
`PUT /api/people/{person_id}/photo` and removes it with `DELETE` on the same
path, and every avatar loads the image from `GET` on that path. The Agent
settings page saves the session personality and agent name the person chose
with `PUT /api/people/{person_id}/agent`, and the personal settings page
saves the color theme with `PUT /api/people/{person_id}/theme-preference`,
the font with `PUT /api/people/{person_id}/font-preference`, the
temperature and distance units with `PUT /api/people/{person_id}/units`, and
the colors of the app with `PUT /api/people/{person_id}/theme-colors`, each as soon as
one is clicked or picked. The same page lists the ways to contact the person
with `GET /api/people/{person_id}/contact-channels`, adds one with `POST` on
that path, and edits or removes one with `PUT` or `DELETE` on
`/api/people/{person_id}/contact-channels/{contact_channel_id}`, each as
soon as the person confirms it. The functions only read the
request and call `UserService`, or `AgentArchetypeService` for the
personality, which owns every rule about personalities. `GET /api/people`
and `POST /api/people` do not use `X-Person-Id`, because they are how a
visitor gets a person id. `GET /api/people/{person_id}/photo` does not
either, because an `<img>` tag cannot send a custom header. Every other
route requires the header person to be the person in the URL.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field, StringConstraints

from backend.api.agent_archetype_router import AgentArchetypeServiceDependency
from backend.api.image_upload import (
    build_immutable_image_response,
    read_image_upload_within_limit,
)
from backend.api.person_dependencies import (
    UrlPersonIdDependency,
    UserServiceDependency,
)
from backend.schemas.agent_archetype_models import AgentName
from backend.schemas.contact_channel_models import ContactChannel, ContactChannelEntry
from backend.schemas.gear_models import (
    CitySuggestion,
    DistanceUnit,
    FontPreference,
    Person,
    PersonGenre,
    PersonLevel,
    TemperatureUnit,
    ThemePreference,
)
from backend.user.agent_archetype_service import AgentArchetypeNotFound
from backend.user.person_photo_image import PERSON_PHOTO_MEDIA_TYPE
from backend.user.user_service import (
    ContactChannelNotFound,
    DuplicateContactAddress,
)

people_router = APIRouter(prefix="/people", tags=["People"])

# The sentence the settings page shows when the person adds an address they
# already have. The add route and the edit route both send it.
DUPLICATE_CONTACT_ADDRESS_MESSAGE = "You have already added this address."

TrimmedName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]

# A name that may be left empty. `last_name` uses it because a person with one
# name has no family name to type, and `planner.person.last_name` stores an
# empty string for them.
OptionalTrimmedName = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=200)
]


class CreatePersonBody(BaseModel):
    """JSON body for `POST /api/people`.

    Pydantic rejects an empty `first_name` and a genre that is not one of the
    eight the database allows, so the stored procedure never sees them. The
    two names arrive as separate fields so the server never has to guess where
    a typed name divides.

    Attributes:
        first_name: The given name typed in the first onboarding step.
        last_name: The family name typed in the first step. Required in the
            body but may be an empty string for a person with one name.
        preferred_name: The name from the second step. Null when the person
            skipped it or kept their real name.
        level: The skill level from the third step. Null when skipped.
        genres: The subjects chosen in the third step. Empty when none.
    """

    first_name: TrimmedName
    last_name: OptionalTrimmedName
    preferred_name: TrimmedName | None = None
    level: PersonLevel | None = None
    genres: list[PersonGenre] = Field(default_factory=list)


class UpdatePersonBody(BaseModel):
    """JSON body for `PUT /api/people/{person_id}`.

    The settings page sends every field it shows, so the route replaces the
    whole profile instead of merging a partial one. Pydantic rejects an empty
    `first_name` and an unknown level or genre, as it does for onboarding.
    `last_name` has no default, so a client that does not send it fails
    instead of erasing the stored family name.

    Attributes:
        first_name: The given name in the first name field.
        last_name: The family name in the last name field. May be an empty
            string for a person with one name.
        preferred_name: The name to address the person by. Null or missing
            means "use my first name".
        level: The chosen skill level, or null when none is chosen.
        genres: The chosen subjects. Empty when none.
        home_city: The city picked from `GET /api/places/cities`, or null
            when the person has no home city.
    """

    first_name: TrimmedName
    last_name: OptionalTrimmedName
    preferred_name: TrimmedName | None = None
    level: PersonLevel | None = None
    genres: list[PersonGenre] = Field(default_factory=list)
    home_city: CitySuggestion | None = None


class UpdatePersonAgentBody(BaseModel):
    """JSON body for `PUT /api/people/{person_id}/agent`.

    Attributes:
        agent_archetype_id: The key of the personality card the person picked.
        agent_name: The name the person gave the assistant, trimmed, 1 to 40
            characters.
    """

    agent_archetype_id: Annotated[str, StringConstraints(min_length=1, max_length=32)]
    agent_name: AgentName


class UpdatePersonThemePreferenceBody(BaseModel):
    """JSON body for `PUT /api/people/{person_id}/theme-preference`.

    Pydantic rejects any word other than the three the database allows, so
    the check on the column is a second guard, not the usual path.

    Attributes:
        theme_preference: `light`, `dark`, or `system` to follow the
            operating system.
    """

    theme_preference: ThemePreference


class UpdatePersonFontPreferenceBody(BaseModel):
    """JSON body for `PUT /api/people/{person_id}/font-preference`.

    Pydantic rejects any word that is not a `FontPreference` value, the same
    list the database allows, so the check on the column is a second guard,
    not the usual path.

    Attributes:
        font_preference: One of the `FontPreference` values; `system` is the
            operating system's own font.
    """

    font_preference: FontPreference


class UpdatePersonUnitsBody(BaseModel):
    """JSON body for `PUT /api/people/{person_id}/units`.

    Both units are sent every time, because the Appearance page has one
    toggle for each and one route stores them. Pydantic rejects any word that
    is not a unit value, the same list the database allows, so the check on
    the columns is a second guard, not the usual path.

    Attributes:
        temperature_unit: `celsius` or `fahrenheit`.
        distance_unit: `kilometers` (shown with km/h) or `miles` (shown with
            mph).
    """

    temperature_unit: TemperatureUnit
    distance_unit: DistanceUnit


# One theme color as the browser's color input produces it: `#` and six
# lowercase hex digits. It matches `ck_person_theme_colors` on
# `planner.person`, so the database check is a second guard, not the usual path.
ThemeColorHex = Annotated[str, StringConstraints(pattern=r"^#[0-9a-f]{6}$")]


class UpdatePersonThemeColorsBody(BaseModel):
    """JSON body for `PUT /api/people/{person_id}/theme-colors`.

    The settings page sends all four colors every time. A null color means
    "use the app's built-in color", so a body of four nulls is Reset to
    default. Pydantic rejects any value that is not `#rrggbb` in lowercase.

    Attributes:
        theme_primary_color: The primary accent color, or null.
        theme_secondary_color: The secondary accent color, or null.
        theme_tertiary_color: The tertiary accent color, or null.
        theme_neutral_color: The color that tints backgrounds, text, and
            lines, or null.
    """

    theme_primary_color: ThemeColorHex | None
    theme_secondary_color: ThemeColorHex | None
    theme_tertiary_color: ThemeColorHex | None
    theme_neutral_color: ThemeColorHex | None


@people_router.get(path="", response_model=list[Person])
def list_people(*, user_service: UserServiceDependency) -> list[Person]:
    """Return every person, oldest first.

    An empty list means nobody has made a profile yet, and the home page
    sends the visitor to onboarding.
    """
    return user_service.list_people()


@people_router.post(path="", response_model=Person, status_code=201)
def create_person(
    *, body: CreatePersonBody, user_service: UserServiceDependency
) -> Person:
    """Store the profile that onboarding collected and return it with its id.

    Args:
        body: The answers from the three onboarding steps.
        user_service: The process-wide user service.
    """
    return user_service.create_person(
        first_name=body.first_name,
        last_name=body.last_name,
        preferred_name=body.preferred_name,
        level=body.level,
        genres=body.genres,
    )


@people_router.get(path="/{person_id}", response_model=Person)
def get_person(*, person_id: UrlPersonIdDependency, user_service: UserServiceDependency) -> Person:
    """Return one person.

    Args:
        person_id: The id in the URL.
        user_service: The process-wide user service.

    Raises:
        PersonNotFound: No person has this id (HTTP 404).
    """
    return user_service.get_person(person_id=person_id)


@people_router.put(path="/{person_id}", response_model=Person)
def update_person(
    *, person_id: UrlPersonIdDependency, body: UpdatePersonBody, user_service: UserServiceDependency
) -> Person:
    """Save the settings page and return the updated person.

    The page uses the returned person to refresh the sidebar and the
    "Last updated" time without a second request.

    Args:
        person_id: The id in the URL.
        body: Every field the settings page shows.
        user_service: The process-wide user service.

    Raises:
        PersonNotFound: No person has this id (HTTP 404).
    """
    return user_service.update_person(
        person_id=person_id,
        first_name=body.first_name,
        last_name=body.last_name,
        preferred_name=body.preferred_name,
        level=body.level,
        genres=body.genres,
        home_city=body.home_city,
    )


@people_router.put(path="/{person_id}/agent", response_model=Person)
def update_person_agent(
    *,
    person_id: UrlPersonIdDependency,
    body: UpdatePersonAgentBody,
    agent_archetype_service: AgentArchetypeServiceDependency,
) -> Person:
    """Save the session personality and agent name the person chose, and return the person.

    The Agent settings page uses the returned person to mark the selected
    card, and every session uses it to show the new name and avatar.

    Args:
        person_id: The id in the URL.
        body: The personality and the agent name the person chose.
        agent_archetype_service: The process-wide personality service.

    Raises:
        HTTPException: 404 when no personality has the id.
        PersonNotFound: No person has this id (HTTP 404).
    """
    try:
        return agent_archetype_service.update_person_agent(
            person_id=person_id,
            agent_archetype_id=body.agent_archetype_id,
            agent_name=body.agent_name,
        )
    except AgentArchetypeNotFound:
        raise HTTPException(status_code=404, detail="agent archetype not found") from None


@people_router.put(path="/{person_id}/theme-preference", response_model=Person)
def update_person_theme_preference(
    *,
    person_id: UrlPersonIdDependency,
    body: UpdatePersonThemePreferenceBody,
    user_service: UserServiceDependency,
) -> Person:
    """Save the color theme the person clicked and return the person.

    The personal settings page puts the returned person in place of the old
    one, and the app applies its `theme_preference` to every page at once.

    Args:
        person_id: The id in the URL.
        body: The theme the person picked.
        user_service: The process-wide user service.

    Raises:
        PersonNotFound: No person has this id (HTTP 404).
    """
    return user_service.update_person_theme_preference(
        person_id=person_id, theme_preference=body.theme_preference
    )


@people_router.put(path="/{person_id}/font-preference", response_model=Person)
def update_person_font_preference(
    *,
    person_id: UrlPersonIdDependency,
    body: UpdatePersonFontPreferenceBody,
    user_service: UserServiceDependency,
) -> Person:
    """Save the font the person clicked and return the person.

    The personal settings page puts the returned person in place of the old
    one, and the app draws every page in its `font_preference` at once.

    Args:
        person_id: The id in the URL.
        body: The font the person picked.
        user_service: The process-wide user service.

    Raises:
        PersonNotFound: No person has this id (HTTP 404).
    """
    return user_service.update_person_font_preference(
        person_id=person_id, font_preference=body.font_preference
    )


@people_router.put(path="/{person_id}/units", response_model=Person)
def update_person_units(
    *,
    person_id: UrlPersonIdDependency,
    body: UpdatePersonUnitsBody,
    user_service: UserServiceDependency,
) -> Person:
    """Save the temperature and distance units the person clicked and return the person.

    The Appearance settings page puts the returned person in place of the old
    one, and the weather readouts show the new units at once.

    Args:
        person_id: The id in the URL.
        body: The two units the person has picked.
        user_service: The process-wide user service.

    Raises:
        PersonNotFound: No person has this id (HTTP 404).
    """
    return user_service.update_person_units(
        person_id=person_id,
        temperature_unit=body.temperature_unit,
        distance_unit=body.distance_unit,
    )


@people_router.put(path="/{person_id}/theme-colors", response_model=Person)
def update_person_theme_colors(
    *,
    person_id: UrlPersonIdDependency,
    body: UpdatePersonThemeColorsBody,
    user_service: UserServiceDependency,
) -> Person:
    """Save the colors the person chose for the app and return the person.

    The Appearance settings page puts the returned person in place of the old
    one, and the app rebuilds its palette from the four colors at once.

    Args:
        person_id: The id in the URL.
        body: The four colors, each `#rrggbb` or null.
        user_service: The process-wide user service.

    Raises:
        PersonNotFound: No person has this id (HTTP 404).
    """
    return user_service.update_person_theme_colors(
        person_id=person_id,
        theme_primary_color=body.theme_primary_color,
        theme_secondary_color=body.theme_secondary_color,
        theme_tertiary_color=body.theme_tertiary_color,
        theme_neutral_color=body.theme_neutral_color,
    )


@people_router.put(path="/{person_id}/photo", response_model=Person)
def upload_person_photo(
    *, person_id: UrlPersonIdDependency, photo: UploadFile, user_service: UserServiceDependency
) -> Person:
    """Save the uploaded file as the person's profile photo and return the person.

    The browser sends the file as `multipart/form-data` (the encoding a form
    uses for a file) in a field named `photo`. `read_image_upload_within_limit`
    refuses a file over the shared size limit without reading it whole into
    memory. The returned person carries the new `photo_url`, which the page
    uses to update every avatar at once.

    Args:
        person_id: The id in the URL.
        photo: The uploaded image file.
        user_service: The process-wide user service.

    Raises:
        HTTPException: 413 when the file is over the size limit.
        UnreadableImage: The file is not an image Pillow can open (HTTP 422).
        PersonNotFound: No person has this id (HTTP 404).
    """
    uploaded_image_bytes = read_image_upload_within_limit(
        uploaded_file=photo, file_noun="photo"
    )
    return user_service.store_person_photo(
        person_id=person_id, uploaded_image_bytes=uploaded_image_bytes
    )


@people_router.delete(path="/{person_id}/photo", response_model=Person)
def remove_person_photo(
    *, person_id: UrlPersonIdDependency, user_service: UserServiceDependency
) -> Person:
    """Remove the person's profile photo and return the person.

    The returned person has no `photo_url`, so every avatar shows initials
    again. Removing a photo that does not exist succeeds, because the person
    ends up in the state they asked for.

    Args:
        person_id: The id in the URL.
        user_service: The process-wide user service.

    Raises:
        PersonNotFound: No person has this id (HTTP 404).
    """
    return user_service.remove_person_photo(person_id=person_id)


@people_router.get(
    path="/{person_id}/photo",
    response_class=Response,
    responses={200: {"content": {PERSON_PHOTO_MEDIA_TYPE: {}}}},
)
def get_person_photo(*, person_id: UUID, user_service: UserServiceDependency) -> Response:
    """Send the person's profile photo as an image file.

    Avatars load this path in an `<img>` tag through `Person.photo_url`. The
    response is the JPEG bytes themselves, not JSON, so the browser can show
    and cache it like any other image.

    Args:
        person_id: The id in the URL.
        user_service: The process-wide user service.

    Raises:
        HTTPException: 404 when the person has no photo or the id is unknown.
    """
    person_photo = user_service.get_person_photo(person_id=person_id)
    if person_photo is None:
        raise HTTPException(status_code=404, detail="photo not found")
    return build_immutable_image_response(
        image_bytes=person_photo.image_bytes, media_type=PERSON_PHOTO_MEDIA_TYPE
    )


@people_router.get(
    path="/{person_id}/contact-channels", response_model=list[ContactChannel]
)
def list_contact_channels(
    *, person_id: UrlPersonIdDependency, user_service: UserServiceDependency
) -> list[ContactChannel]:
    """Return the person's contact channels, oldest first, for the Contact section of the settings page.

    Args:
        person_id: The id in the URL.
        user_service: The process-wide user service.
    """
    return user_service.list_contact_channels(person_id=person_id)


@people_router.post(
    path="/{person_id}/contact-channels", response_model=ContactChannel, status_code=201
)
def add_contact_channel(
    *,
    person_id: UrlPersonIdDependency,
    body: ContactChannelEntry,
    user_service: UserServiceDependency,
) -> ContactChannel:
    """Store a new contact channel and return it with its id.

    `ContactChannelEntry` has already checked the address for its type and
    put it in its stored form, so a bad email or phone number is a 422
    before this runs.

    Args:
        person_id: The id in the URL.
        body: The channel type and the address the person typed.
        user_service: The process-wide user service.

    Raises:
        HTTPException: 409 when the person already added this address.
        PersonNotFound: No person has this id (HTTP 404).
    """
    try:
        return user_service.add_contact_channel(
            person_id=person_id, contact_channel_entry=body
        )
    except DuplicateContactAddress:
        raise HTTPException(
            status_code=409, detail=DUPLICATE_CONTACT_ADDRESS_MESSAGE
        ) from None


@people_router.put(
    path="/{person_id}/contact-channels/{contact_channel_id}",
    response_model=ContactChannel,
)
def update_contact_channel(
    *,
    person_id: UrlPersonIdDependency,
    contact_channel_id: UUID,
    body: ContactChannelEntry,
    user_service: UserServiceDependency,
) -> ContactChannel:
    """Replace the type and address of one contact channel and return it.

    The page sends the whole channel, so this is a `PUT`: the stored type and
    address both become what the body holds.

    Args:
        person_id: The id in the URL.
        contact_channel_id: The channel to change.
        body: The new channel type and address.
        user_service: The process-wide user service.

    Raises:
        HTTPException: 404 when the person has no channel with this id, and
            409 when the person already has this address on another channel.
    """
    try:
        return user_service.update_contact_channel(
            person_id=person_id,
            contact_channel_id=contact_channel_id,
            contact_channel_entry=body,
        )
    except ContactChannelNotFound:
        raise HTTPException(status_code=404, detail="contact channel not found") from None
    except DuplicateContactAddress:
        raise HTTPException(
            status_code=409, detail=DUPLICATE_CONTACT_ADDRESS_MESSAGE
        ) from None


@people_router.delete(
    path="/{person_id}/contact-channels/{contact_channel_id}", status_code=204
)
def delete_contact_channel(
    *, person_id: UrlPersonIdDependency, contact_channel_id: UUID, user_service: UserServiceDependency
) -> Response:
    """Remove one contact channel. The response has no body.

    Args:
        person_id: The id in the URL.
        contact_channel_id: The channel to remove.
        user_service: The process-wide user service.

    Raises:
        HTTPException: 404 when the person has no channel with this id.
    """
    try:
        user_service.delete_contact_channel(
            person_id=person_id, contact_channel_id=contact_channel_id
        )
    except ContactChannelNotFound:
        raise HTTPException(status_code=404, detail="contact channel not found") from None
    return Response(status_code=204)
