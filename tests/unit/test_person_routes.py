"""Checks the `X-Person-Id` header rule and the people routes, including the photo and contact channel routes, through FastAPI.

A fake `UserService` and a fake `GearService` stand in for the real ones, so
the tests run the real routes and dependencies with no database. The gear
inventory route is the person-scoped route the header rule is checked on.
"""

from datetime import UTC, datetime
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.gear_router import gear_router
from backend.api.image_upload import MAX_IMAGE_UPLOAD_BYTES
from backend.api.person_router import people_router
from backend.api.plan_error_handlers import register_plan_error_handlers
from backend.bin.uploaded_image import UnreadableImage
from backend.schemas.contact_channel_models import ContactChannel, ContactChannelEntry
from backend.schemas.gear_models import (
    CitySuggestion,
    GearInventory,
    OwnedGearUsage,
    Person,
    PersonPhoto,
)
from backend.user.gear_service import GearItemChangeRejected, GearItemNotOwned
from backend.user.user_service import (
    ContactChannelNotFound,
    DuplicateContactAddress,
    PersonNotFound,
)

KNOWN_PERSON_ID = UUID("00000000-0000-0000-0000-0000000000d1")
OWNED_ITEM_ID = UUID("00000000-0000-0000-0000-0000000000f1")
ARCHIVED_ITEM_ID = UUID("00000000-0000-0000-0000-0000000000f2")
UNKNOWN_ITEM_ID = UUID("00000000-0000-0000-0000-0000000000f3")
PERSON_HEADERS = {"X-Person-Id": str(KNOWN_PERSON_ID)}
GEAR_INVENTORY_URL = "/gear/inventory"
KNOWN_PERSON_PHOTO_URL = f"/people/{KNOWN_PERSON_ID}/photo"
STORED_JPEG_BYTES = b"\xff\xd8\xff stored jpeg"
UNREADABLE_UPLOAD_BYTES = b"not an image"
KNOWN_CONTACT_CHANNEL_ID = UUID("00000000-0000-0000-0000-0000000000e1")
UNKNOWN_CONTACT_CHANNEL_ID = UUID("00000000-0000-0000-0000-0000000000e2")
STORED_CONTACT_ADDRESS = "maya@example.com"
KNOWN_PERSON_CONTACT_CHANNELS_URL = f"/people/{KNOWN_PERSON_ID}/contact-channels"


def build_contact_channel(*, contact_address: str) -> ContactChannel:
    """Build one stored email channel of the known person for a fake service to return."""
    return ContactChannel(
        contact_channel_id=KNOWN_CONTACT_CHANNEL_ID,
        person_id=KNOWN_PERSON_ID,
        channel_type="email",
        contact_address=contact_address,
        created_at=datetime(year=2026, month=10, day=18, tzinfo=UTC),
    )


def build_person(*, preferred_name: str = "Maya") -> Person:
    """Build one stored person for a fake service to return."""
    return Person.model_validate(
        {
            "person_id": KNOWN_PERSON_ID,
            "first_name": "Maya",
            "last_name": "Lin",
            "preferred_name": preferred_name,
            "agent_archetype_id": "production_assistant",
            "agent_name": "Production Assistant",
            "agent_archetype_avatar_path": "/agent-archetypes/production_assistant.webp",
            "theme_preference": "system",
            "font_preference": "geist",
            "temperature_unit": "celsius",
            "distance_unit": "kilometers",
            "created_at": datetime(year=2026, month=10, day=1, tzinfo=UTC),
            "updated_at": datetime(year=2026, month=10, day=1, tzinfo=UTC),
        }
    )


class FakeUserService:
    """Knows one person and records what the routes asked for."""

    def __init__(self) -> None:
        """Start with no recorded calls."""
        self.created_arguments: list[dict[str, object]] = []
        self.updated_arguments: list[dict[str, object]] = []
        self.saved_theme_preferences: list[str] = []
        self.saved_font_preferences: list[str] = []
        self.saved_units: list[dict[str, str]] = []
        self.saved_theme_colors: list[dict[str, str | None]] = []
        self.uploaded_photo_bytes: list[bytes] = []
        self.received_contact_channel_entries: list[ContactChannelEntry] = []
        self.has_photo = True

    def get_person(self, *, person_id: UUID) -> Person:
        """Return the known person, or raise for any other id."""
        if person_id != KNOWN_PERSON_ID:
            raise PersonNotFound
        return build_person()

    def list_people(self) -> list[Person]:
        """Return the one known person."""
        return [build_person()]

    def create_person(self, **arguments: object) -> Person:
        """Record the arguments and return the known person."""
        self.created_arguments.append(arguments)
        return build_person()

    def update_person(self, *, person_id: UUID, **arguments: object) -> Person:
        """Record the arguments, or raise for an unknown id as the real service does."""
        if person_id != KNOWN_PERSON_ID:
            raise PersonNotFound
        self.updated_arguments.append(arguments)
        return build_person()

    def update_person_theme_preference(self, *, person_id: UUID, theme_preference: str) -> Person:
        """Record the theme, or raise for an unknown id as the real service does."""
        if person_id != KNOWN_PERSON_ID:
            raise PersonNotFound
        self.saved_theme_preferences.append(theme_preference)
        return build_person()

    def update_person_font_preference(self, *, person_id: UUID, font_preference: str) -> Person:
        """Record the font, or raise for an unknown id as the real service does."""
        if person_id != KNOWN_PERSON_ID:
            raise PersonNotFound
        self.saved_font_preferences.append(font_preference)
        return build_person()

    def update_person_units(self, *, person_id: UUID, **units: str) -> Person:
        """Record the two units, or raise for an unknown id as the real service does."""
        if person_id != KNOWN_PERSON_ID:
            raise PersonNotFound
        self.saved_units.append(units)
        return build_person()

    def update_person_theme_colors(self, *, person_id: UUID, **theme_colors: str | None) -> Person:
        """Record the four colors, or raise for an unknown id as the real service does."""
        if person_id != KNOWN_PERSON_ID:
            raise PersonNotFound
        self.saved_theme_colors.append(theme_colors)
        return build_person()

    def store_person_photo(self, *, person_id: UUID, uploaded_image_bytes: bytes) -> Person:
        """Record the upload, refusing an unknown id or unreadable bytes as the real service does."""
        if person_id != KNOWN_PERSON_ID:
            raise PersonNotFound
        if uploaded_image_bytes == UNREADABLE_UPLOAD_BYTES:
            raise UnreadableImage
        self.uploaded_photo_bytes.append(uploaded_image_bytes)
        return build_person()

    def remove_person_photo(self, *, person_id: UUID) -> Person:
        """Forget the photo, or raise for an unknown id."""
        if person_id != KNOWN_PERSON_ID:
            raise PersonNotFound
        self.has_photo = False
        return build_person()

    def get_person_photo(self, *, person_id: UUID) -> PersonPhoto | None:
        """Return the stored JPEG while the known person has a photo."""
        if person_id != KNOWN_PERSON_ID or not self.has_photo:
            return None
        return PersonPhoto(
            person_id=person_id,
            image_bytes=STORED_JPEG_BYTES,
            updated_at=datetime(year=2026, month=10, day=17, tzinfo=UTC),
        )

    def list_contact_channels(self, *, person_id: UUID) -> list[ContactChannel]:
        """Return the one stored channel."""
        return [build_contact_channel(contact_address=STORED_CONTACT_ADDRESS)]

    def add_contact_channel(
        self, *, person_id: UUID, contact_channel_entry: ContactChannelEntry
    ) -> ContactChannel:
        """Record the entry, refusing an unknown person or the stored address as the real service does."""
        if person_id != KNOWN_PERSON_ID:
            raise PersonNotFound
        if contact_channel_entry.contact_address == STORED_CONTACT_ADDRESS:
            raise DuplicateContactAddress
        self.received_contact_channel_entries.append(contact_channel_entry)
        return build_contact_channel(contact_address=contact_channel_entry.contact_address)

    def update_contact_channel(
        self,
        *,
        person_id: UUID,
        contact_channel_id: UUID,
        contact_channel_entry: ContactChannelEntry,
    ) -> ContactChannel:
        """Record the entry, refusing an unknown channel as the real service does."""
        if contact_channel_id != KNOWN_CONTACT_CHANNEL_ID:
            raise ContactChannelNotFound
        self.received_contact_channel_entries.append(contact_channel_entry)
        return build_contact_channel(contact_address=contact_channel_entry.contact_address)

    def delete_contact_channel(self, *, person_id: UUID, contact_channel_id: UUID) -> None:
        """Refuse an unknown channel as the real service does."""
        if contact_channel_id != KNOWN_CONTACT_CHANNEL_ID:
            raise ContactChannelNotFound


class FakeGearInventoryService:
    """Stands in for the inventory methods of `GearService` that the gear routes call.

    It records whose inventory was asked for, and refuses item changes the way
    the real service does. The card methods have their own fake in
    `gear_service_fake.py`.
    """

    def __init__(self) -> None:
        """Start with no recorded calls."""
        self.inventory_person_ids: list[UUID] = []

    def get_inventory(self, *, person_id: UUID) -> GearInventory:
        """Record the id and return an empty inventory."""
        self.inventory_person_ids.append(person_id)
        return GearInventory()

    def set_gear_default(
        self, *, person_id: UUID, item_id: UUID, is_default: bool
    ) -> GearInventory:
        """Refuse an unknown or archived item, as the real service does."""
        if item_id == ARCHIVED_ITEM_ID:
            raise GearItemChangeRejected(detail="an archived item cannot be the default")
        if item_id != OWNED_ITEM_ID:
            raise GearItemNotOwned
        return GearInventory()

    def count_owned_gear_usage(self, *, person_id: UUID, item_id: UUID) -> OwnedGearUsage:
        """Return that one plan and two shots use the item."""
        return OwnedGearUsage(plan_count=1, shot_count=2)

    def set_gear_archived(
        self, *, person_id: UUID, item_id: UUID, is_archived: bool
    ) -> GearInventory:
        """Refuse an unknown item."""
        if item_id != OWNED_ITEM_ID:
            raise GearItemNotOwned
        return GearInventory()


@pytest.fixture(name="fake_user_service")
def fake_user_service_fixture() -> FakeUserService:
    """Return the fake user service the test client's app uses."""
    return FakeUserService()


@pytest.fixture(name="fake_gear_service")
def fake_gear_service_fixture() -> FakeGearInventoryService:
    """Return the fake gear service the test client's app uses."""
    return FakeGearInventoryService()


@pytest.fixture(name="client")
def client_fixture(
    fake_user_service: FakeUserService, fake_gear_service: FakeGearInventoryService
) -> TestClient:
    """Build an app with the real routers and the fake services."""
    app = FastAPI()
    app.state.user_service = fake_user_service
    app.state.gear_service = fake_gear_service
    register_plan_error_handlers(app)
    app.include_router(router=people_router)
    app.include_router(router=gear_router)
    return TestClient(app=app, headers=PERSON_HEADERS)


def test_a_gear_route_without_the_header_is_a_400(client: TestClient) -> None:
    """A request that names no person is refused before any service call."""
    del client.headers["X-Person-Id"]
    response = client.get(url=GEAR_INVENTORY_URL)

    assert response.status_code == 400


def test_a_gear_route_with_an_unknown_person_is_a_404(client: TestClient) -> None:
    """An id with no row is refused, so a stale profile cannot act."""
    response = client.get(
        url=GEAR_INVENTORY_URL,
        headers={"X-Person-Id": "00000000-0000-0000-0000-0000000000ff"},
    )

    assert response.status_code == 404


def test_a_gear_route_passes_the_header_person_to_the_service(
    client: TestClient, fake_gear_service: FakeGearInventoryService
) -> None:
    """The route reads the gear of the person the browser chose."""
    response = client.get(url=GEAR_INVENTORY_URL, headers=PERSON_HEADERS)

    assert response.status_code == 200
    assert fake_gear_service.inventory_person_ids == [KNOWN_PERSON_ID]


def test_list_people_returns_the_profiles(client: TestClient) -> None:
    """The home page reads this list to choose between its two screens."""
    response = client.get(url="/people")

    assert response.status_code == 200
    assert [person["preferred_name"] for person in response.json()] == ["Maya"]


def test_create_person_returns_201_and_hands_the_answers_to_the_service(
    client: TestClient, fake_user_service: FakeUserService
) -> None:
    """The three onboarding steps arrive as one body."""
    response = client.post(
        url="/people",
        json={
            "first_name": "  Maya ",
            "last_name": " Lin ",
            "level": "mid",
            "genres": ["portrait", "sky"],
        },
    )

    assert response.status_code == 201
    assert fake_user_service.created_arguments == [
        {
            "first_name": "Maya",
            "last_name": "Lin",
            "preferred_name": None,
            "level": "mid",
            "genres": ["portrait", "sky"],
        }
    ]


@pytest.mark.parametrize(
    "bad_body",
    [
        {"first_name": "   ", "last_name": "Lin"},
        {"first_name": "Maya"},
        {"first_name": "Maya", "last_name": "Lin", "level": "expert"},
        {"first_name": "Maya", "last_name": "Lin", "genres": ["street"]},
    ],
)
def test_create_person_rejects_a_value_the_database_would_refuse(
    client: TestClient, bad_body: dict[str, object]
) -> None:
    """Pydantic answers 422 before any stored function runs."""
    response = client.post(url="/people", json=bad_body)

    assert response.status_code == 422


def test_create_person_accepts_an_empty_last_name_for_a_person_with_one_name(
    client: TestClient, fake_user_service: FakeUserService
) -> None:
    """A person with one name types only the first name and leaves the last name empty."""
    response = client.post(url="/people", json={"first_name": "Kai", "last_name": ""})

    assert response.status_code == 201
    assert fake_user_service.created_arguments[0]["first_name"] == "Kai"
    assert fake_user_service.created_arguments[0]["last_name"] == ""


def test_get_person_returns_403_when_the_header_names_someone_else(client: TestClient) -> None:
    """A URL for a different person than `X-Person-Id` is a 403."""
    response = client.get(url="/people/00000000-0000-0000-0000-0000000000ff")

    assert response.status_code == 403


def test_update_person_hands_every_settings_field_to_the_service(
    client: TestClient, fake_user_service: FakeUserService
) -> None:
    """The settings page sends the whole profile, including the picked city."""
    response = client.put(
        url=f"/people/{KNOWN_PERSON_ID}",
        json={
            "first_name": " Maya ",
            "last_name": " Lin ",
            "preferred_name": "May",
            "level": "professional",
            "genres": ["sky"],
            "home_city": {
                "locality": "Miami",
                "administrative_area_level_1": "Florida",
                "country": "United States",
            },
        },
    )

    assert response.status_code == 200
    assert fake_user_service.updated_arguments == [
        {
            "first_name": "Maya",
            "last_name": "Lin",
            "preferred_name": "May",
            "level": "professional",
            "genres": ["sky"],
            "home_city": CitySuggestion(
                locality="Miami",
                administrative_area_level_1="Florida",
                country="United States",
            ),
        }
    ]


def test_update_person_returns_403_when_the_header_names_someone_else(
    client: TestClient,
) -> None:
    """Saving a different person's profile is a 403, not a silent success."""
    response = client.put(
        url="/people/00000000-0000-0000-0000-0000000000ff",
        json={"first_name": "Maya", "last_name": "Lin"},
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    "bad_body",
    [
        {"first_name": "", "last_name": "Lin"},
        {"first_name": "Maya"},
        {"first_name": "Maya", "last_name": "Lin", "level": "expert"},
        {"first_name": "Maya", "last_name": "Lin", "genres": ["street"]},
        {"first_name": "Maya", "last_name": "Lin", "home_city": {"locality": "Miami"}},
    ],
)
def test_update_person_rejects_a_value_the_database_would_refuse(
    client: TestClient, bad_body: dict[str, object]
) -> None:
    """Pydantic answers 422 before any stored function runs, including a city with no country."""
    response = client.put(url=f"/people/{KNOWN_PERSON_ID}", json=bad_body)

    assert response.status_code == 422


def test_update_person_theme_preference_hands_the_theme_to_the_service(
    client: TestClient, fake_user_service: FakeUserService
) -> None:
    """A theme click on the settings page reaches the service as the word the page sent."""
    response = client.put(
        url=f"/people/{KNOWN_PERSON_ID}/theme-preference", json={"theme_preference": "light"}
    )

    assert response.status_code == 200
    assert fake_user_service.saved_theme_preferences == ["light"]


def test_update_person_theme_preference_returns_403_for_someone_else(client: TestClient) -> None:
    """Saving a theme for a different person than the header is a 403."""
    response = client.put(
        url="/people/00000000-0000-0000-0000-0000000000ff/theme-preference",
        json={"theme_preference": "dark"},
    )

    assert response.status_code == 403


def test_update_person_theme_preference_rejects_an_unknown_theme(
    client: TestClient, fake_user_service: FakeUserService
) -> None:
    """Pydantic answers 422 for a theme the database would refuse, before the service runs."""
    response = client.put(
        url=f"/people/{KNOWN_PERSON_ID}/theme-preference", json={"theme_preference": "sepia"}
    )

    assert response.status_code == 422
    assert fake_user_service.saved_theme_preferences == []


def test_update_person_font_preference_hands_the_font_to_the_service(
    client: TestClient, fake_user_service: FakeUserService
) -> None:
    """A font click on the settings page reaches the service as the word the page sent."""
    response = client.put(
        url=f"/people/{KNOWN_PERSON_ID}/font-preference",
        json={"font_preference": "shantell_sans"},
    )

    assert response.status_code == 200
    assert fake_user_service.saved_font_preferences == ["shantell_sans"]


def test_update_person_units_hands_both_units_to_the_service(
    client: TestClient, fake_user_service: FakeUserService
) -> None:
    """A unit click on the Appearance page reaches the service with both words the page sent."""
    response = client.put(
        url=f"/people/{KNOWN_PERSON_ID}/units",
        json={"temperature_unit": "fahrenheit", "distance_unit": "miles"},
    )

    assert response.status_code == 200
    assert fake_user_service.saved_units == [
        {"temperature_unit": "fahrenheit", "distance_unit": "miles"}
    ]


def test_update_person_units_rejects_a_unit_that_does_not_exist(
    client: TestClient, fake_user_service: FakeUserService
) -> None:
    """A word that is not a unit is a 422 and nothing is saved."""
    response = client.put(
        url=f"/people/{KNOWN_PERSON_ID}/units",
        json={"temperature_unit": "kelvin", "distance_unit": "miles"},
    )

    assert response.status_code == 422
    assert fake_user_service.saved_units == []


def test_update_person_units_returns_403_for_someone_else(client: TestClient) -> None:
    """Saving units for a different person than the header is a 403."""
    response = client.put(
        url="/people/00000000-0000-0000-0000-0000000000ff/units",
        json={"temperature_unit": "celsius", "distance_unit": "kilometers"},
    )

    assert response.status_code == 403


def test_update_person_font_preference_returns_403_for_someone_else(client: TestClient) -> None:
    """Saving a font for a different person than the header is a 403."""
    response = client.put(
        url="/people/00000000-0000-0000-0000-0000000000ff/font-preference",
        json={"font_preference": "inter"},
    )

    assert response.status_code == 403


def test_update_person_font_preference_rejects_an_unknown_font(
    client: TestClient, fake_user_service: FakeUserService
) -> None:
    """Pydantic answers 422 for a font the database would refuse, before the service runs."""
    response = client.put(
        url=f"/people/{KNOWN_PERSON_ID}/font-preference", json={"font_preference": "comic_sans"}
    )

    assert response.status_code == 422
    assert fake_user_service.saved_font_preferences == []


def test_update_person_theme_colors_hands_the_four_colors_to_the_service(
    client: TestClient, fake_user_service: FakeUserService
) -> None:
    """A color pick reaches the service with all four values, and a null stays null."""
    response = client.put(
        url=f"/people/{KNOWN_PERSON_ID}/theme-colors",
        json={
            "theme_primary_color": "#3366ff",
            "theme_secondary_color": None,
            "theme_tertiary_color": "#00aa55",
            "theme_neutral_color": None,
        },
    )

    assert response.status_code == 200
    assert fake_user_service.saved_theme_colors == [
        {
            "theme_primary_color": "#3366ff",
            "theme_secondary_color": None,
            "theme_tertiary_color": "#00aa55",
            "theme_neutral_color": None,
        }
    ]


def test_update_person_theme_colors_accepts_four_nulls_as_reset_to_default(
    client: TestClient, fake_user_service: FakeUserService
) -> None:
    """Reset to default sends four nulls, and the service stores them as they are."""
    response = client.put(
        url=f"/people/{KNOWN_PERSON_ID}/theme-colors",
        json={
            "theme_primary_color": None,
            "theme_secondary_color": None,
            "theme_tertiary_color": None,
            "theme_neutral_color": None,
        },
    )

    assert response.status_code == 200
    assert set(fake_user_service.saved_theme_colors[0].values()) == {None}


def test_update_person_theme_colors_returns_403_for_someone_else(client: TestClient) -> None:
    """Saving colors for a different person than the header is a 403."""
    response = client.put(
        url="/people/00000000-0000-0000-0000-0000000000ff/theme-colors",
        json={
            "theme_primary_color": "#3366ff",
            "theme_secondary_color": None,
            "theme_tertiary_color": None,
            "theme_neutral_color": None,
        },
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    "bad_color",
    ["red", "#36f", "#3366FF", "3366ff", "#3366ffaa", "#33660g"],
)
def test_update_person_theme_colors_rejects_a_value_that_is_not_lowercase_hex(
    client: TestClient, fake_user_service: FakeUserService, bad_color: str
) -> None:
    """Pydantic answers 422 for a color the database check would refuse, before the service runs."""
    response = client.put(
        url=f"/people/{KNOWN_PERSON_ID}/theme-colors",
        json={
            "theme_primary_color": bad_color,
            "theme_secondary_color": None,
            "theme_tertiary_color": None,
            "theme_neutral_color": None,
        },
    )

    assert response.status_code == 422
    assert fake_user_service.saved_theme_colors == []


def test_update_person_theme_colors_requires_all_four_fields(
    client: TestClient, fake_user_service: FakeUserService
) -> None:
    """A body that leaves a color out is a 422, so a missing field is never saved as a reset."""
    response = client.put(
        url=f"/people/{KNOWN_PERSON_ID}/theme-colors", json={"theme_primary_color": "#3366ff"}
    )

    assert response.status_code == 422
    assert fake_user_service.saved_theme_colors == []


def test_the_gear_item_routes_answer_404_for_an_unknown_item_and_409_for_an_archived_default(
    client: TestClient,
) -> None:
    """The menu's actions say why they were refused."""
    owned_response = client.post(
        url=f"/gear/items/{OWNED_ITEM_ID}/archive",
        headers=PERSON_HEADERS,
        json={"is_archived": True},
    )
    unknown_response = client.post(
        url=f"/gear/items/{UNKNOWN_ITEM_ID}/archive",
        headers=PERSON_HEADERS,
        json={"is_archived": True},
    )
    archived_default_response = client.post(
        url=f"/gear/items/{ARCHIVED_ITEM_ID}/default",
        headers=PERSON_HEADERS,
        json={"is_default": True},
    )

    assert owned_response.status_code == 200
    assert unknown_response.status_code == 404
    assert unknown_response.json() == {"detail": "gear item not found"}
    assert archived_default_response.status_code == 409


def test_the_gear_usage_route_returns_the_plans_and_shots_that_use_the_item(
    client: TestClient,
) -> None:
    """The Gear screen reads this before an archive to warn the person."""
    response = client.get(url=f"/gear/items/{OWNED_ITEM_ID}/usage", headers=PERSON_HEADERS)

    assert response.status_code == 200
    assert response.json() == {"plan_count": 1, "shot_count": 2}


def test_upload_person_photo_hands_the_file_bytes_to_the_service(
    client: TestClient, fake_user_service: FakeUserService
) -> None:
    """The settings page sends the file as a multipart field named `photo`."""
    response = client.put(
        url=KNOWN_PERSON_PHOTO_URL,
        files={"photo": ("me.png", b"png bytes", "image/png")},
    )

    assert response.status_code == 200
    assert fake_user_service.uploaded_photo_bytes == [b"png bytes"]


def test_upload_person_photo_refuses_a_file_over_the_size_limit(
    client: TestClient, fake_user_service: FakeUserService
) -> None:
    """A file one byte over the limit is a 413 and never reaches the service."""
    response = client.put(
        url=KNOWN_PERSON_PHOTO_URL,
        files={"photo": ("big.jpg", b"0" * (MAX_IMAGE_UPLOAD_BYTES + 1), "image/jpeg")},
    )

    assert response.status_code == 413
    assert fake_user_service.uploaded_photo_bytes == []


@pytest.mark.parametrize(
    ("photo_url", "uploaded_bytes", "expected_status_code"),
    [
        (KNOWN_PERSON_PHOTO_URL, UNREADABLE_UPLOAD_BYTES, 422),
        ("/people/00000000-0000-0000-0000-0000000000ff/photo", b"png bytes", 403),
    ],
)
def test_upload_person_photo_says_why_it_was_refused(
    client: TestClient, photo_url: str, uploaded_bytes: bytes, expected_status_code: int
) -> None:
    """A file that is not an image is a 422, and another person's URL is a 403."""
    response = client.put(
        url=photo_url,
        files={"photo": ("file.png", uploaded_bytes, "image/png")},
    )

    assert response.status_code == expected_status_code


def test_get_person_photo_returns_the_jpeg_with_a_long_cache_time(client: TestClient) -> None:
    """The avatar `<img>` gets the image bytes, which the browser may keep for a year."""
    response = client.get(url=KNOWN_PERSON_PHOTO_URL)

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert "immutable" in response.headers["cache-control"]
    assert response.content == STORED_JPEG_BYTES


def test_remove_person_photo_leaves_no_photo_to_load(client: TestClient) -> None:
    """After removal the photo path is a 404, so no avatar can show the old photo."""
    remove_response = client.delete(url=KNOWN_PERSON_PHOTO_URL)
    photo_response = client.get(url=KNOWN_PERSON_PHOTO_URL)

    assert remove_response.status_code == 200
    assert photo_response.status_code == 404


def test_a_person_response_includes_the_photo_url_field(client: TestClient) -> None:
    """Every person the API returns says where its photo is, or null when there is none."""
    response = client.get(url=f"/people/{KNOWN_PERSON_ID}")

    assert response.status_code == 200
    assert response.json()["photo_url"] is None


def test_list_contact_channels_returns_the_stored_channels(client: TestClient) -> None:
    """The Contact section reads this list when the settings page opens."""
    response = client.get(url=KNOWN_PERSON_CONTACT_CHANNELS_URL)

    assert response.status_code == 200
    assert [channel["contact_address"] for channel in response.json()] == [STORED_CONTACT_ADDRESS]


def test_add_contact_channel_passes_the_cleaned_address_to_the_service(
    client: TestClient, fake_user_service: FakeUserService
) -> None:
    """The body is cleaned by `ContactChannelEntry` before the service sees it."""
    response = client.post(
        url=KNOWN_PERSON_CONTACT_CHANNELS_URL,
        json={"channel_type": "mobile", "contact_address": " +1 (305) 555-1234 "},
    )

    assert response.status_code == 201
    assert fake_user_service.received_contact_channel_entries[0].contact_address == "+13055551234"


def test_add_contact_channel_refuses_an_invalid_phone_number_before_the_service(
    client: TestClient, fake_user_service: FakeUserService
) -> None:
    """A number without a country code is a 422, and nothing reaches the service."""
    response = client.post(
        url=KNOWN_PERSON_CONTACT_CHANNELS_URL,
        json={"channel_type": "phone", "contact_address": "305 555 1234"},
    )

    assert response.status_code == 422
    assert fake_user_service.received_contact_channel_entries == []


def test_add_contact_channel_refuses_an_unknown_channel_type(client: TestClient) -> None:
    """Only the types the database check allows are accepted."""
    response = client.post(
        url=KNOWN_PERSON_CONTACT_CHANNELS_URL,
        json={"channel_type": "fax", "contact_address": "+13055551234"},
    )

    assert response.status_code == 422


def test_add_contact_channel_reports_a_duplicate_address_as_a_409(client: TestClient) -> None:
    """The page shows the sentence in `detail`, so the person knows why nothing was added."""
    response = client.post(
        url=KNOWN_PERSON_CONTACT_CHANNELS_URL,
        json={"channel_type": "email", "contact_address": "Maya@Example.com"},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "You have already added this address."


def test_add_contact_channel_for_someone_else_is_a_403(client: TestClient) -> None:
    """A different person's URL cannot gain a contact channel."""
    response = client.post(
        url="/people/00000000-0000-0000-0000-0000000000ff/contact-channels",
        json={"channel_type": "website", "contact_address": "maya.photo"},
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    argnames=("contact_channel_id", "expected_status_code"),
    argvalues=[(KNOWN_CONTACT_CHANNEL_ID, 200), (UNKNOWN_CONTACT_CHANNEL_ID, 404)],
)
def test_update_contact_channel_changes_only_a_known_channel(
    client: TestClient, contact_channel_id: UUID, expected_status_code: int
) -> None:
    """Editing a channel the person does not have is a 404, not a silent success."""
    response = client.put(
        url=f"{KNOWN_PERSON_CONTACT_CHANNELS_URL}/{contact_channel_id}",
        json={"channel_type": "instagram", "contact_address": "@maya.shoots"},
    )

    assert response.status_code == expected_status_code


@pytest.mark.parametrize(
    argnames=("contact_channel_id", "expected_status_code"),
    argvalues=[(KNOWN_CONTACT_CHANNEL_ID, 204), (UNKNOWN_CONTACT_CHANNEL_ID, 404)],
)
def test_delete_contact_channel_removes_only_a_known_channel(
    client: TestClient, contact_channel_id: UUID, expected_status_code: int
) -> None:
    """Deleting a channel the person does not have is a 404."""
    response = client.delete(url=f"{KNOWN_PERSON_CONTACT_CHANNELS_URL}/{contact_channel_id}")

    assert response.status_code == expected_status_code
