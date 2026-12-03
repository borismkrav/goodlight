"""Own the people who use the app: the profile picker, onboarding, settings, photos, contact channels, and person lookups.

`UserService` lists the people who can be chosen, creates a person from the
onboarding answers, saves the settings page, stores the color theme and the
font a person picks, stores the temperature and distance units a person
picks, stores the colors a person chooses for the app, stores
and removes a person's profile photo, lists, adds, edits, and deletes the ways
to contact a person (their contact channels), and reads one person or one
photo by id. It is the only code that calls `planner.get_person`,
`planner.list_person`, `planner.insert_person`, `planner.update_person`,
`planner.update_person_theme_preference`,
`planner.update_person_font_preference`, `planner.update_person_units`,
`planner.update_person_theme_colors`,
`planner.upsert_person_photo`, `planner.delete_person_photo`,
`planner.get_person_photo`, and the four contact channel functions, so it runs
them itself through `DbService`. A person's gear belongs to `GearService`.
"""

from uuid import UUID

from psycopg.errors import UniqueViolation

from backend.bin.db_service import DbService
from backend.schemas.contact_channel_models import ContactChannel, ContactChannelEntry
from backend.schemas.gear_models import (
    CitySuggestion,
    DistanceUnit,
    FontPreference,
    Person,
    PersonGenre,
    PersonLevel,
    PersonPhoto,
    TemperatureUnit,
    ThemePreference,
)
from backend.user.person_photo_image import crop_to_centered_square_jpeg


def build_profile_parameters(
    *,
    first_name: str,
    last_name: str,
    preferred_name: str | None,
    level: PersonLevel | None,
    genres: list[PersonGenre],
) -> dict[str, object]:
    """Turn the profile answers into the stored function arguments both screens share.

    Onboarding and the settings page ask the same questions, and both must
    store them the same way: the first and last name are stored exactly as
    typed in their own fields, a missing preferred name falls back to the first
    name so the person is always addressed by something, and a genre chosen
    twice is stored once. Names are never split here, because a rule that
    splits one typed name cannot know which part is the family name in every
    language. Keeping these rules here means the two stored functions cannot
    drift apart.

    Args:
        first_name: The given name, such as "Maya".
        last_name: The family name, such as "Lin". Empty for a person with one
            name, because `planner.person.last_name` requires a value.
        preferred_name: The name to address the person by, or None to use
            the first name.
        level: The skill level, or None when the person did not choose one.
        genres: The subjects the person photographs, empty when none.

    Returns:
        The `_first_name`, `_last_name`, `_preferred_name`, `_level`, and
        `_genres` arguments, keyed the way `DbService` passes them.
    """
    unique_genres = list(dict.fromkeys(genres))
    return {
        "_first_name": first_name,
        "_last_name": last_name,
        "_preferred_name": preferred_name or first_name,
        "_level": level,
        "_genres": unique_genres,
    }


class PersonNotFound(Exception):
    """Raised when `planner.person` has no row for a person id the caller supplied.

    `planner.person` holds the app users, the people who sign in. The id can
    be the person being read or changed, or the person who would own a new row,
    such as the owner of a new contact in `ParticipantService.create_participant`
    or the person a contact channel is added to. A contact on a shoot is not a
    row of `planner.person`; a missing contact raises `ParticipantNotFound`
    instead.
    """


class ContactChannelNotFound(Exception):
    """Raised when the person has no contact channel with the requested id.

    A channel id that belongs to another person raises this too, so a request
    cannot learn whether that id exists.
    """


class DuplicateContactAddress(Exception):
    """Raised when the person already has a contact channel with the same address.

    `uq_contact_channel_person_contact_address` refuses the write, and the
    route reports it as a 409 with a sentence the settings page can show.
    """


class UserService:
    """Read, create, and update people, store their theme and font, store or remove their profile photos, and keep their contact channels.

    The database is passed in so a test can replace it.
    """

    def __init__(self, *, db_service: DbService) -> None:
        """Keep the database that runs the person stored functions.

        Args:
            db_service: The Postgres connection every service in the process shares.
        """
        self._db_service = db_service

    def get_person(self, *, person_id: UUID) -> Person:
        """Return the person with this id by calling `planner.get_person`.

        The browser sends the id of the profile the visitor chose, so an id
        that matches no row is a request error, not an empty result.

        Args:
            person_id: The id the browser sent in `X-Person-Id`.

        Returns:
            The person.

        Raises:
            PersonNotFound: No row has this id.
        """
        person = self._db_service.call_sp_one_or_none(
            sp_name="planner.get_person",
            parameters={"_person_id": person_id},
            row_model=Person,
        )
        if person is None:
            raise PersonNotFound
        return person

    def list_people(self) -> list[Person]:
        """Return every person, oldest first, so the home page can offer them as profiles."""
        return self._db_service.call_sp_many(
            sp_name="planner.list_person",
            parameters={},
            row_model=Person,
        )

    def create_person(
        self,
        *,
        first_name: str,
        last_name: str,
        preferred_name: str | None,
        level: PersonLevel | None,
        genres: list[PersonGenre],
    ) -> Person:
        """Store the profile the onboarding steps collected.

        The name, preferred name, and genres go through
        `build_profile_parameters`, the same rules the settings page uses.

        Args:
            first_name: The given name typed in the first step.
            last_name: The family name typed in the first step, empty when the
                person has one name.
            preferred_name: The name from the second step, or None when the
                person skipped it or kept their real name.
            level: The skill level from the third step, or None when skipped.
            genres: The subjects chosen in the third step, empty when none.

        Returns:
            The stored person with the id the database generated.
        """
        profile_parameters = build_profile_parameters(
            first_name=first_name,
            last_name=last_name,
            preferred_name=preferred_name,
            level=level,
            genres=genres,
        )
        return self._db_service.call_sp_one(
            sp_name="planner.insert_person",
            parameters=profile_parameters,
            row_model=Person,
        )

    def update_person(
        self,
        *,
        person_id: UUID,
        first_name: str,
        last_name: str,
        preferred_name: str | None,
        level: PersonLevel | None,
        genres: list[PersonGenre],
        home_city: CitySuggestion | None,
    ) -> Person:
        """Save the settings page by calling `planner.update_person`.

        The page sends every field, so every editable column is replaced.
        The name, preferred name, and genres follow the same rules as
        onboarding through `build_profile_parameters`. The home city comes
        from the city search, which gives an empty string for a city with no
        state or province; it is stored as null so "no state" has one
        spelling in the table.

        Args:
            person_id: The person whose settings are saved.
            first_name: The given name in the first name field.
            last_name: The family name in the last name field, empty when the
                person has one name.
            preferred_name: The name to address the person by, or None to
                use the first name.
            level: The chosen skill level, or None when none is chosen.
            genres: The chosen subjects, empty when none.
            home_city: The city picked from the city search, or None when
                the person cleared it.

        Returns:
            The updated person, with `updated_at` set to the time of the save.

        Raises:
            PersonNotFound: No row has this id.
        """
        home_locality = None
        home_administrative_area_level_1 = None
        home_country = None
        if home_city is not None:
            home_locality = home_city.locality
            home_administrative_area_level_1 = (
                home_city.administrative_area_level_1 or None
            )
            home_country = home_city.country
        profile_parameters = build_profile_parameters(
            first_name=first_name,
            last_name=last_name,
            preferred_name=preferred_name,
            level=level,
            genres=genres,
        )
        updated_person = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_person",
            parameters={
                "_person_id": person_id,
                **profile_parameters,
                "_locality": home_locality,
                "_administrative_area_level_1": home_administrative_area_level_1,
                "_country": home_country,
            },
            row_model=Person,
        )
        if updated_person is None:
            raise PersonNotFound
        return updated_person

    def update_person_theme_preference(
        self, *, person_id: UUID, theme_preference: ThemePreference
    ) -> Person:
        """Save the color theme a person picked by calling `planner.update_person_theme_preference`.

        The settings page saves a theme the moment it is clicked, without the
        two-second wait the profile fields use, so the person sees the new
        theme at once. Only the theme changes; `updated_at` keeps the time of
        the last profile save.

        Args:
            person_id: The person whose theme is saved.
            theme_preference: `light`, `dark`, or `system` to follow the
                operating system.

        Returns:
            The person with the new `theme_preference`, so the page can apply
            it without loading the person again.

        Raises:
            PersonNotFound: No row has this id.
        """
        updated_person = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_person_theme_preference",
            parameters={"_person_id": person_id, "_theme_preference": theme_preference},
            row_model=Person,
        )
        if updated_person is None:
            raise PersonNotFound
        return updated_person

    def update_person_font_preference(
        self, *, person_id: UUID, font_preference: FontPreference
    ) -> Person:
        """Save the font a person picked by calling `planner.update_person_font_preference`.

        The settings page saves a font the moment it is clicked, without the
        two-second wait the profile fields use, so the person sees every
        screen redrawn in it at once. Only the font changes; `updated_at`
        keeps the time of the last profile save.

        Args:
            person_id: The person whose font is saved.
            font_preference: One of the `FontPreference` values; `system`
                is the operating system's own font.

        Returns:
            The person with the new `font_preference`, so the page can apply
            it without loading the person again.

        Raises:
            PersonNotFound: No row has this id.
        """
        updated_person = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_person_font_preference",
            parameters={"_person_id": person_id, "_font_preference": font_preference},
            row_model=Person,
        )
        if updated_person is None:
            raise PersonNotFound
        return updated_person

    def update_person_units(
        self, *, person_id: UUID, temperature_unit: TemperatureUnit, distance_unit: DistanceUnit
    ) -> Person:
        """Save the units a person picked by calling `planner.update_person_units`.

        The Appearance page saves a unit the moment it is clicked, and sends
        both units together so one stored function covers both toggles. Only
        the two unit columns change; `updated_at` keeps the time of the last
        profile save.

        Args:
            person_id: The person whose units are saved.
            temperature_unit: `celsius` or `fahrenheit`.
            distance_unit: `kilometers` (shown with km/h) or `miles` (shown
                with mph).

        Returns:
            The person with the new units, so the page can apply them without
            loading the person again.

        Raises:
            PersonNotFound: No row has this id.
        """
        updated_person = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_person_units",
            parameters={
                "_person_id": person_id,
                "_temperature_unit": temperature_unit,
                "_distance_unit": distance_unit,
            },
            row_model=Person,
        )
        if updated_person is None:
            raise PersonNotFound
        return updated_person

    def update_person_theme_colors(
        self,
        *,
        person_id: UUID,
        theme_primary_color: str | None,
        theme_secondary_color: str | None,
        theme_tertiary_color: str | None,
        theme_neutral_color: str | None,
    ) -> Person:
        """Save the colors a person chose for the app by calling `planner.update_person_theme_colors`.

        All four colors are saved together, because the settings page sends
        the whole choice each time. A null color clears that choice so the app
        keeps its built-in color for it, and four nulls is how Reset to default
        is stored. Only the colors change; `updated_at` keeps the time of the
        last profile save.

        Args:
            person_id: The person whose colors are saved.
            theme_primary_color: The primary accent color as `#rrggbb`, or null.
            theme_secondary_color: The secondary accent color as `#rrggbb`, or null.
            theme_tertiary_color: The tertiary accent color as `#rrggbb`, or null.
            theme_neutral_color: The color that tints backgrounds, text, and
                lines, as `#rrggbb`, or null.

        Returns:
            The person with the new colors, so the page can apply them without
            loading the person again.

        Raises:
            PersonNotFound: No row has this id.
        """
        updated_person = self._db_service.call_sp_one_or_none(
            sp_name="planner.update_person_theme_colors",
            parameters={
                "_person_id": person_id,
                "_theme_primary_color": theme_primary_color,
                "_theme_secondary_color": theme_secondary_color,
                "_theme_tertiary_color": theme_tertiary_color,
                "_theme_neutral_color": theme_neutral_color,
            },
            row_model=Person,
        )
        if updated_person is None:
            raise PersonNotFound
        return updated_person

    def store_person_photo(self, *, person_id: UUID, uploaded_image_bytes: bytes) -> Person:
        """Crop an uploaded photo to a square JPEG and save it as the person's photo.

        The upload is cropped before it is stored, so `planner.person_photo`
        only ever holds the small square JPEG that every avatar shows, never
        the original file of several megabytes. A second upload replaces the
        first.

        Args:
            person_id: The person whose photo is saved.
            uploaded_image_bytes: The file the browser uploaded.

        Returns:
            The person with the new `photo_url`, so the settings page can
            update every avatar without loading the person again.

        Raises:
            UnreadableImage: The file is not an image Pillow can open.
            PersonNotFound: No row has this id.
        """
        square_jpeg_bytes = crop_to_centered_square_jpeg(
            uploaded_image_bytes=uploaded_image_bytes
        )
        person_with_photo = self._db_service.call_sp_one_or_none(
            sp_name="planner.upsert_person_photo",
            parameters={"_person_id": person_id, "_image_bytes": square_jpeg_bytes},
            row_model=Person,
        )
        if person_with_photo is None:
            raise PersonNotFound
        return person_with_photo

    def remove_person_photo(self, *, person_id: UUID) -> Person:
        """Delete the person's photo so every avatar goes back to their initials.

        A person who has no photo is returned unchanged instead of raising,
        because the result the settings page wants (no photo) is already true.

        Args:
            person_id: The person whose photo is removed.

        Returns:
            The person with `photo_url` set to None.

        Raises:
            PersonNotFound: No row has this id.
        """
        person_without_photo = self._db_service.call_sp_one_or_none(
            sp_name="planner.delete_person_photo",
            parameters={"_person_id": person_id},
            row_model=Person,
        )
        if person_without_photo is None:
            raise PersonNotFound
        return person_without_photo

    def get_person_photo(self, *, person_id: UUID) -> PersonPhoto | None:
        """Return the person's stored photo by calling `planner.get_person_photo`.

        This is the only method that reads the image bytes, and only the
        photo route calls it, so a profile lookup never carries the photo.

        Args:
            person_id: The person whose photo the browser asked for.

        Returns:
            The photo, or None when the person has no photo or the id is unknown.
        """
        return self._db_service.call_sp_one_or_none(
            sp_name="planner.get_person_photo",
            parameters={"_person_id": person_id},
            row_model=PersonPhoto,
        )

    def list_contact_channels(self, *, person_id: UUID) -> list[ContactChannel]:
        """Return the ways to contact a person, oldest first, by calling `planner.list_person_contact_channels`.

        The personal settings page shows this list under Contact. An empty
        list means the person has added none; an unknown id also returns an
        empty list, because the page only asks for the person it already
        loaded.
        """
        return self._db_service.call_sp_many(
            sp_name="planner.list_person_contact_channels",
            parameters={"_person_id": person_id},
            row_model=ContactChannel,
        )

    def add_contact_channel(
        self, *, person_id: UUID, contact_channel_entry: ContactChannelEntry
    ) -> ContactChannel:
        """Store a new contact channel for a person by calling `planner.insert_contact_channel`.

        The settings page saves a channel the moment the person adds it,
        without the two-second wait the profile fields use.
        `contact_channel_entry` has already put the address in its stored
        form, so the unique key can see a duplicate.

        Args:
            person_id: The person who adds the channel.
            contact_channel_entry: The channel type and the cleaned address.

        Returns:
            The stored channel with the id the database generated.

        Raises:
            PersonNotFound: No person has this id.
            DuplicateContactAddress: The person already has this address.
        """
        added_contact_channel = self._write_contact_channel_refusing_duplicate_address(
            sp_name="planner.insert_contact_channel",
            parameters={
                "_person_id": person_id,
                "_channel_type": contact_channel_entry.channel_type,
                "_contact_address": contact_channel_entry.contact_address,
            },
        )
        if added_contact_channel is None:
            raise PersonNotFound
        return added_contact_channel

    def update_contact_channel(
        self,
        *,
        person_id: UUID,
        contact_channel_id: UUID,
        contact_channel_entry: ContactChannelEntry,
    ) -> ContactChannel:
        """Replace the type and address of one contact channel by calling `planner.update_contact_channel`.

        The stored function only changes a channel that belongs to
        `person_id`, so a request cannot edit another person's channel.

        Args:
            person_id: The person who owns the channel.
            contact_channel_id: The channel to change.
            contact_channel_entry: The new channel type and cleaned address.

        Returns:
            The channel as stored after the change.

        Raises:
            ContactChannelNotFound: The person has no channel with this id.
            DuplicateContactAddress: The person already has this address on
                another channel.
        """
        updated_contact_channel = self._write_contact_channel_refusing_duplicate_address(
            sp_name="planner.update_contact_channel",
            parameters={
                "_person_id": person_id,
                "_contact_channel_id": contact_channel_id,
                "_channel_type": contact_channel_entry.channel_type,
                "_contact_address": contact_channel_entry.contact_address,
            },
        )
        if updated_contact_channel is None:
            raise ContactChannelNotFound
        return updated_contact_channel

    def delete_contact_channel(self, *, person_id: UUID, contact_channel_id: UUID) -> None:
        """Remove one contact channel by calling `planner.delete_contact_channel`.

        The stored function returns the removed row, so an id that matched
        nothing is told apart from a real delete. Reporting that case lets the
        page see that its list was out of date instead of silently doing
        nothing.

        Args:
            person_id: The person who owns the channel.
            contact_channel_id: The channel to remove.

        Raises:
            ContactChannelNotFound: The person has no channel with this id.
        """
        deleted_contact_channel = self._db_service.call_sp_one_or_none(
            sp_name="planner.delete_contact_channel",
            parameters={"_person_id": person_id, "_contact_channel_id": contact_channel_id},
            row_model=ContactChannel,
        )
        if deleted_contact_channel is None:
            raise ContactChannelNotFound

    def _write_contact_channel_refusing_duplicate_address(
        self, *, sp_name: str, parameters: dict[str, object]
    ) -> ContactChannel | None:
        """Run the insert or update stored function and turn a unique key error into `DuplicateContactAddress`.

        Adding and editing a channel can both hit
        `uq_contact_channel_person_contact_address`, and both must report it
        the same way. It is the only unique key either function can break:
        the primary key is generated on insert and never changed on update,
        so any `UniqueViolation` here means the address is a duplicate. The
        database decides, instead of a lookup before the write, so two quick
        saves of one address cannot both get in.

        Args:
            sp_name: `planner.insert_contact_channel` or
                `planner.update_contact_channel`.
            parameters: The arguments for that function.

        Returns:
            The written channel, or None when the function matched no row.

        Raises:
            DuplicateContactAddress: The person already has this address.
        """
        try:
            return self._db_service.call_sp_one_or_none(
                sp_name=sp_name, parameters=parameters, row_model=ContactChannel
            )
        except UniqueViolation:
            raise DuplicateContactAddress from None
