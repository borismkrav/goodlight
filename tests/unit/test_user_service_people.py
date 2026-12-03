"""Checks how `UserService` turns onboarding answers, settings, and photo uploads into a stored person.

The fake database keeps the arguments of `planner.insert_person`,
`planner.update_person`, and `planner.upsert_person_photo`, so the tests see
exactly what would reach those stored functions. No database is opened.
"""

import io
from datetime import UTC, datetime
from typing import cast
from uuid import UUID

import pytest
from PIL import Image

from backend.bin.db_service import DbService
from backend.bin.uploaded_image import UnreadableImage
from backend.schemas.gear_models import CitySuggestion, Person, PersonGenre, PersonLevel
from backend.user.person_photo_image import PERSON_PHOTO_SIDE_PX
from backend.user.user_service import PersonNotFound, UserService
from tests.unit.stored_function_db_fake import StoredFunctionDbFake

NEW_PERSON_ID = UUID("00000000-0000-0000-0000-0000000000c1")
KNOWN_PERSON_ID = UUID("00000000-0000-0000-0000-0000000000c2")
PHOTO_UPLOADED_AT = datetime(year=2026, month=10, day=17, hour=9, tzinfo=UTC)


def build_known_person(*, photo_updated_at: datetime | None) -> Person:
    """Build the known person as `planner.persons` would return them."""
    return Person.model_validate(
        {
            "person_id": KNOWN_PERSON_ID,
            "first_name": "Kai",
            "last_name": "Thorne",
            "preferred_name": "Kai",
            "agent_archetype_id": "production_assistant",
            "agent_name": "Production Assistant",
            "agent_archetype_avatar_path": "/agent-archetypes/production_assistant.webp",
            "theme_preference": "system",
            "font_preference": "geist",
            "temperature_unit": "celsius",
            "distance_unit": "kilometers",
            "created_at": datetime(year=2026, month=10, day=1, tzinfo=UTC),
            "updated_at": datetime(year=2026, month=10, day=1, tzinfo=UTC),
            "photo_updated_at": photo_updated_at,
        }
    )


def build_png_bytes(*, width_px: int, height_px: int) -> bytes:
    """Build a solid-color PNG of the given size, standing in for an uploaded file."""
    image_buffer = io.BytesIO()
    Image.new(mode="RGB", size=(width_px, height_px), color=(200, 120, 40)).save(
        fp=image_buffer, format="PNG"
    )
    return image_buffer.getvalue()


class RecordingPeopleDb(StoredFunctionDbFake):
    """Stand-in for `DbService` that keeps what the person stored functions received.

    Each method is named after the stored function it fakes. Only
    `KNOWN_PERSON_ID` can be updated, so a test can also check the
    unknown-id case.
    """

    def __init__(self) -> None:
        """Start with no inserted or updated people."""
        self.inserted_arguments: list[dict[str, object]] = []
        self.updated_arguments: list[dict[str, object]] = []
        self.saved_theme_preferences: list[str] = []
        self.saved_font_preferences: list[str] = []
        self.saved_units: list[tuple[str, str]] = []
        self.saved_theme_colors: list[dict[str, object]] = []
        self.stored_photo_bytes: list[bytes] = []

    def insert_person(
        self,
        *,
        first_name: str,
        last_name: str,
        preferred_name: str,
        level: str | None,
        genres: list[str],
    ) -> Person:
        """Keep the arguments and return a person built from them."""
        self.inserted_arguments.append(
            {
                "first_name": first_name,
                "last_name": last_name,
                "preferred_name": preferred_name,
                "level": level,
                "genres": genres,
            }
        )
        return Person.model_validate(
            {
                "person_id": NEW_PERSON_ID,
                "first_name": first_name,
                "last_name": last_name,
                "preferred_name": preferred_name,
                "level": level,
                "genres": genres,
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

    def update_person(self, *, person_id: UUID, **columns: object) -> Person | None:
        """Keep the new column values and return the person, or None for an unknown id."""
        if person_id != KNOWN_PERSON_ID:
            return None
        self.updated_arguments.append(columns)
        return Person.model_validate(
            {
                "person_id": person_id,
                **columns,
                "agent_archetype_id": "production_assistant",
                "agent_name": "Production Assistant",
                "agent_archetype_avatar_path": "/agent-archetypes/production_assistant.webp",
                "theme_preference": "system",
                "font_preference": "geist",
                "temperature_unit": "celsius",
                "distance_unit": "kilometers",
                "created_at": datetime(year=2026, month=10, day=1, tzinfo=UTC),
                "updated_at": datetime(year=2026, month=10, day=17, tzinfo=UTC),
            }
        )

    def update_person_theme_preference(
        self, *, person_id: UUID, theme_preference: str
    ) -> Person | None:
        """Keep the theme and return the person with it, or None for an unknown id."""
        if person_id != KNOWN_PERSON_ID:
            return None
        self.saved_theme_preferences.append(theme_preference)
        stored_person = build_known_person(photo_updated_at=None)
        return stored_person.model_copy(update={"theme_preference": theme_preference})

    def update_person_font_preference(
        self, *, person_id: UUID, font_preference: str
    ) -> Person | None:
        """Keep the font and return the person with it, or None for an unknown id."""
        if person_id != KNOWN_PERSON_ID:
            return None
        self.saved_font_preferences.append(font_preference)
        stored_person = build_known_person(photo_updated_at=None)
        return stored_person.model_copy(update={"font_preference": font_preference})

    def update_person_units(
        self, *, person_id: UUID, temperature_unit: str, distance_unit: str
    ) -> Person | None:
        """Keep the two units and return the person with them, or None for an unknown id."""
        if person_id != KNOWN_PERSON_ID:
            return None
        self.saved_units.append((temperature_unit, distance_unit))
        stored_person = build_known_person(photo_updated_at=None)
        return stored_person.model_copy(
            update={"temperature_unit": temperature_unit, "distance_unit": distance_unit}
        )

    def update_person_theme_colors(
        self, *, person_id: UUID, **theme_colors: str | None
    ) -> Person | None:
        """Keep the four colors and return the person with them, or None for an unknown id."""
        if person_id != KNOWN_PERSON_ID:
            return None
        self.saved_theme_colors.append({"person_id": person_id, **theme_colors})
        stored_person = build_known_person(photo_updated_at=None)
        return stored_person.model_copy(update=theme_colors)

    def list_person(self) -> list[Person]:
        """Return nobody, the state before the first profile exists."""
        return []

    def upsert_person_photo(self, *, person_id: UUID, image_bytes: bytes) -> Person | None:
        """Keep the photo bytes and return the person with a photo, or None for an unknown id."""
        if person_id != KNOWN_PERSON_ID:
            return None
        self.stored_photo_bytes.append(image_bytes)
        return build_known_person(photo_updated_at=PHOTO_UPLOADED_AT)

    def delete_person_photo(self, *, person_id: UUID) -> Person | None:
        """Return the person without a photo, or None for an unknown id."""
        if person_id != KNOWN_PERSON_ID:
            return None
        return build_known_person(photo_updated_at=None)


def build_user_service(*, people_db: RecordingPeopleDb) -> UserService:
    """Wire the fake database into a `UserService`."""
    return UserService(db_service=cast(DbService, people_db))


@pytest.mark.parametrize(
    ("first_name", "last_name"),
    [
        ("Maya", "Lin"),
        ("Mary Ann", "Smith"),
        ("Kai", ""),
        ("愛子", "Tanaka-Meyer"),
    ],
)
def test_create_person_stores_the_two_names_exactly_as_typed(
    first_name: str, last_name: str
) -> None:
    """Each name goes to its own column untouched, with no rule that splits a name.

    "Mary Ann" stays whole in the first name, and a one-name person has an
    empty last name, which `planner.person.last_name` accepts.
    """
    people_db = RecordingPeopleDb()
    user_service = build_user_service(people_db=people_db)

    user_service.create_person(
        first_name=first_name,
        last_name=last_name,
        preferred_name=None,
        level=None,
        genres=[],
    )

    assert people_db.inserted_arguments[0]["first_name"] == first_name
    assert people_db.inserted_arguments[0]["last_name"] == last_name


def test_create_person_uses_the_first_name_when_no_preferred_name_was_given() -> None:
    """A skipped second step leaves the person addressed by their first name."""
    people_db = RecordingPeopleDb()
    user_service = build_user_service(people_db=people_db)

    person = user_service.create_person(
        first_name="Maya",
        last_name="Lin",
        preferred_name=None,
        level=None,
        genres=[],
    )

    assert person.preferred_name == "Maya"
    assert people_db.inserted_arguments[0]["last_name"] == "Lin"
    assert people_db.inserted_arguments[0]["level"] is None


def test_create_person_keeps_the_choices_from_the_third_step_without_repeats() -> None:
    """The level is stored as chosen and a repeated genre is stored once."""
    people_db = RecordingPeopleDb()
    user_service = build_user_service(people_db=people_db)
    level: PersonLevel = "professional"
    genres: list[PersonGenre] = ["portrait", "sky", "portrait"]

    user_service.create_person(
        first_name="Kai",
        last_name="Thorne",
        preferred_name="Mac",
        level=level,
        genres=genres,
    )

    assert people_db.inserted_arguments[0] == {
        "first_name": "Kai",
        "last_name": "Thorne",
        "preferred_name": "Mac",
        "level": "professional",
        "genres": ["portrait", "sky"],
    }


def test_list_people_returns_the_stored_rows() -> None:
    """An empty table gives an empty list, which the home page treats as no profiles."""
    user_service = build_user_service(people_db=RecordingPeopleDb())

    assert user_service.list_people() == []


def test_update_person_applies_the_onboarding_name_rules_and_stores_the_home_city() -> None:
    """Settings store the names as typed and drop repeated genres the way onboarding does."""
    people_db = RecordingPeopleDb()
    user_service = build_user_service(people_db=people_db)

    updated_person = user_service.update_person(
        person_id=KNOWN_PERSON_ID,
        first_name="Kai",
        last_name="Thorne",
        preferred_name=None,
        level="mid",
        genres=["sky", "sky"],
        home_city=CitySuggestion(
            locality="Miami",
            administrative_area_level_1="Florida",
            country="United States",
        ),
    )

    assert people_db.updated_arguments[0] == {
        "first_name": "Kai",
        "last_name": "Thorne",
        "preferred_name": "Kai",
        "level": "mid",
        "genres": ["sky"],
        "locality": "Miami",
        "administrative_area_level_1": "Florida",
        "country": "United States",
    }
    assert updated_person.locality == "Miami"


def test_update_person_stores_a_missing_state_as_null_and_a_cleared_city_as_null() -> None:
    """An empty state from the city search and a cleared city both reach the table as null."""
    people_db = RecordingPeopleDb()
    user_service = build_user_service(people_db=people_db)

    user_service.update_person(
        person_id=KNOWN_PERSON_ID,
        first_name="Kai",
        last_name="",
        preferred_name=None,
        level=None,
        genres=[],
        home_city=CitySuggestion(
            locality="Monaco", administrative_area_level_1="", country="Monaco"
        ),
    )
    user_service.update_person(
        person_id=KNOWN_PERSON_ID,
        first_name="Kai",
        last_name="",
        preferred_name=None,
        level=None,
        genres=[],
        home_city=None,
    )

    assert people_db.updated_arguments[0]["administrative_area_level_1"] is None
    assert people_db.updated_arguments[1]["locality"] is None
    assert people_db.updated_arguments[1]["country"] is None


def test_update_person_raises_for_an_unknown_id() -> None:
    """A save for an id with no row is reported, so the route can answer 404."""
    user_service = build_user_service(people_db=RecordingPeopleDb())

    with pytest.raises(PersonNotFound):
        user_service.update_person(
            person_id=NEW_PERSON_ID,
            first_name="Kai",
            last_name="",
            preferred_name=None,
            level=None,
            genres=[],
            home_city=None,
        )


def test_update_person_theme_preference_stores_the_theme_and_returns_the_person() -> None:
    """The picked theme reaches `planner.update_person_theme_preference` and comes back on the person."""
    people_db = RecordingPeopleDb()
    user_service = build_user_service(people_db=people_db)

    updated_person = user_service.update_person_theme_preference(
        person_id=KNOWN_PERSON_ID, theme_preference="dark"
    )

    assert people_db.saved_theme_preferences == ["dark"]
    assert updated_person.theme_preference == "dark"


def test_update_person_theme_preference_raises_for_an_unknown_id() -> None:
    """A theme save for an id with no row is reported, so the route can answer 404."""
    user_service = build_user_service(people_db=RecordingPeopleDb())

    with pytest.raises(PersonNotFound):
        user_service.update_person_theme_preference(
            person_id=NEW_PERSON_ID, theme_preference="light"
        )


def test_update_person_font_preference_stores_the_font_and_returns_the_person() -> None:
    """The picked font reaches `planner.update_person_font_preference` and comes back on the person."""
    people_db = RecordingPeopleDb()
    user_service = build_user_service(people_db=people_db)

    updated_person = user_service.update_person_font_preference(
        person_id=KNOWN_PERSON_ID, font_preference="ibm_plex_sans"
    )

    assert people_db.saved_font_preferences == ["ibm_plex_sans"]
    assert updated_person.font_preference == "ibm_plex_sans"


def test_update_person_font_preference_raises_for_an_unknown_id() -> None:
    """A font save for an id with no row is reported, so the route can answer 404."""
    user_service = build_user_service(people_db=RecordingPeopleDb())

    with pytest.raises(PersonNotFound):
        user_service.update_person_font_preference(person_id=NEW_PERSON_ID, font_preference="inter")


def test_update_person_units_stores_both_units_and_returns_the_person() -> None:
    """Both units reach `planner.update_person_units` and come back on the person."""
    people_db = RecordingPeopleDb()
    user_service = build_user_service(people_db=people_db)

    updated_person = user_service.update_person_units(
        person_id=KNOWN_PERSON_ID, temperature_unit="fahrenheit", distance_unit="miles"
    )

    assert people_db.saved_units == [("fahrenheit", "miles")]
    assert updated_person.temperature_unit == "fahrenheit"
    assert updated_person.distance_unit == "miles"


def test_update_person_units_raises_for_an_unknown_id() -> None:
    """A units save for an id with no row is reported, so the route can answer 404."""
    user_service = build_user_service(people_db=RecordingPeopleDb())

    with pytest.raises(PersonNotFound):
        user_service.update_person_units(
            person_id=NEW_PERSON_ID, temperature_unit="celsius", distance_unit="kilometers"
        )


def test_update_person_theme_colors_stores_the_four_colors_and_returns_the_person() -> None:
    """The four colors reach `planner.update_person_theme_colors`, and a null clears that color."""
    people_db = RecordingPeopleDb()
    user_service = build_user_service(people_db=people_db)

    updated_person = user_service.update_person_theme_colors(
        person_id=KNOWN_PERSON_ID,
        theme_primary_color="#3366ff",
        theme_secondary_color=None,
        theme_tertiary_color="#00aa55",
        theme_neutral_color=None,
    )

    assert people_db.saved_theme_colors == [
        {
            "person_id": KNOWN_PERSON_ID,
            "theme_primary_color": "#3366ff",
            "theme_secondary_color": None,
            "theme_tertiary_color": "#00aa55",
            "theme_neutral_color": None,
        }
    ]
    assert updated_person.theme_primary_color == "#3366ff"
    assert updated_person.theme_secondary_color is None


def test_update_person_theme_colors_raises_for_an_unknown_id() -> None:
    """A color save for an id with no row is reported, so the route can answer 404."""
    user_service = build_user_service(people_db=RecordingPeopleDb())

    with pytest.raises(PersonNotFound):
        user_service.update_person_theme_colors(
            person_id=NEW_PERSON_ID,
            theme_primary_color=None,
            theme_secondary_color=None,
            theme_tertiary_color=None,
            theme_neutral_color=None,
        )


def test_store_person_photo_stores_a_square_jpeg_and_not_the_uploaded_file() -> None:
    """A wide PNG reaches the database as the small square JPEG every avatar shows."""
    people_db = RecordingPeopleDb()
    user_service = build_user_service(people_db=people_db)

    person = user_service.store_person_photo(
        person_id=KNOWN_PERSON_ID,
        uploaded_image_bytes=build_png_bytes(width_px=1200, height_px=800),
    )

    stored_image = Image.open(fp=io.BytesIO(people_db.stored_photo_bytes[0]))
    assert stored_image.format == "JPEG"
    assert stored_image.size == (PERSON_PHOTO_SIDE_PX, PERSON_PHOTO_SIDE_PX)
    assert person.photo_url is not None


def test_store_person_photo_refuses_a_file_that_is_not_an_image() -> None:
    """Nothing reaches the database when the upload cannot be read as an image."""
    people_db = RecordingPeopleDb()
    user_service = build_user_service(people_db=people_db)

    with pytest.raises(UnreadableImage):
        user_service.store_person_photo(
            person_id=KNOWN_PERSON_ID, uploaded_image_bytes=b"not an image"
        )

    assert people_db.stored_photo_bytes == []


def test_store_person_photo_raises_for_an_unknown_id() -> None:
    """A photo for an id with no row is reported, so the route can answer 404."""
    user_service = build_user_service(people_db=RecordingPeopleDb())

    with pytest.raises(PersonNotFound):
        user_service.store_person_photo(
            person_id=NEW_PERSON_ID,
            uploaded_image_bytes=build_png_bytes(width_px=10, height_px=10),
        )


def test_remove_person_photo_returns_the_person_without_a_photo_url() -> None:
    """After removal the avatar has no URL to load, so it shows initials."""
    user_service = build_user_service(people_db=RecordingPeopleDb())

    person = user_service.remove_person_photo(person_id=KNOWN_PERSON_ID)

    assert person.photo_url is None


def test_the_photo_url_changes_when_the_photo_is_uploaded_again() -> None:
    """The upload time is in the URL, so the browser cannot reuse a cached old photo."""
    first_person = build_known_person(photo_updated_at=PHOTO_UPLOADED_AT)
    second_person = build_known_person(
        photo_updated_at=datetime(year=2026, month=10, day=17, hour=9, second=1, tzinfo=UTC)
    )

    assert first_person.photo_url == (
        f"/api/people/{KNOWN_PERSON_ID}/photo?v={int(PHOTO_UPLOADED_AT.timestamp() * 1000)}"
    )
    assert first_person.photo_url != second_person.photo_url
