"""Plain data records the busy-photographer seed passes between its steps.

`busy_photographer_builder` and `busy_photographer_timeline` create these records
in memory, and `seed_busy_photographer.py` writes them to the scratch database.
Keeping the record types in one module lets the builder, the timeline code and
the writer share them without importing each other.
"""

import random
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime

from busy_photographer_vocabulary import ShootTheme


def make_id(*, rng: random.Random) -> uuid.UUID:
    """Return a random-looking version 4 id that is the same on every run.

    A fixed seed must give identical rows, so the id comes from the seeded
    generator instead of `uuid.uuid4`.

    Args:
        rng: The seeded random generator.
    """
    return uuid.UUID(int=rng.getrandbits(128), version=4)


@dataclass(frozen=True)
class PlaceChoice:
    """A real place from the catalog tables, used for one plan's location.

    Attributes:
        locality_id: Key in `caches.locality`.
        locality: City name.
        administrative_area_level_1: State or region, if the catalog has one.
        country: Country name.
        timezone_name: IANA timezone of the city, used for sun times.
        latitude: City latitude in degrees.
        longitude: City longitude in degrees.
        poi_id: Key in `caches.poi`, or None for a city with no catalog spot.
        poi_name: Name of the spot, or None.
        place_display_name: What the plan text says: the spot name, else the city.
    """

    locality_id: str
    locality: str
    administrative_area_level_1: str | None
    country: str | None
    timezone_name: str
    latitude: float
    longitude: float
    poi_id: str | None
    poi_name: str | None
    place_display_name: str


@dataclass(frozen=True)
class OwnedKit:
    """One camera body and the lenses that fit it, all owned by the photographer.

    Attributes:
        camera: The body, as (item_id, display_name).
        lenses: The lenses usable on that body, as (item_id, display_name).
    """

    camera: tuple[uuid.UUID, str]
    lenses: tuple[tuple[uuid.UUID, str], ...]


@dataclass
class ChannelDraft:
    """One way to reach a contact.

    Attributes:
        channel_type: A value `planner.contact_channel.channel_type` allows.
        contact_address: The address, in the format that channel type requires.
    """

    channel_type: str
    contact_address: str


@dataclass
class ParticipantDraft:
    """One contact in the photographer's contact list.

    Attributes:
        participant_id: New primary key.
        first_name: Given name.
        last_name: Family name.
        display_name: Short name shown instead of the full name, or None.
        notes_text: Free-text note about the contact.
        is_archived: True for a contact the photographer no longer works with.
        channels: Ways to reach the contact.
    """

    participant_id: uuid.UUID
    first_name: str
    last_name: str
    display_name: str | None
    notes_text: str
    is_archived: bool
    channels: list[ChannelDraft]


@dataclass(frozen=True)
class SeedCatalog:
    """Everything a plan can be built from, loaded once before any plan is made.

    Attributes:
        places_with_spot: Catalog places that have a spot, for approved plans.
        cities_without_spot: Cities with no spot, for plans that have no location yet.
        roster: Every contact.
        owned_kits: The photographer's bodies, each with its fitting lenses.
    """

    places_with_spot: list[PlaceChoice]
    cities_without_spot: list[PlaceChoice]
    roster: list[ParticipantDraft]
    owned_kits: list[OwnedKit]


@dataclass
class UsedTexts:
    """Titles already given to a plan, so no two plans share one.

    Attributes:
        plan_names: Plan names used so far.
        user_requests: Session requests used so far.
    """

    plan_names: set[str] = field(default_factory=set)
    user_requests: set[str] = field(default_factory=set)


@dataclass
class ShotDraft:
    """One planned photo.

    Attributes:
        shot_id: New primary key.
        title: Short name of the shot.
        description: How to take it.
        shot_type: A value `planner.shot.shot_type` allows, or None.
        pose: Direction for the subject, or None.
        lighting: Lighting note, or None.
        shot_status: suggested, accepted or removed.
        capture_status: planned, captured or skipped.
        captured_at: When it was captured, or None.
        duration_minutes: Length of its block on the timeline.
    """

    shot_id: uuid.UUID
    title: str
    description: str
    shot_type: str | None
    pose: str | None
    lighting: str | None
    shot_status: str
    capture_status: str
    captured_at: datetime | None
    duration_minutes: int


@dataclass
class SetupDraft:
    """A group of shots taken from one camera position.

    Attributes:
        shot_setup_id: New primary key.
        setup_name: Name of the group.
        location_index: Position of its location in the plan's location list.
        shots: The shots in the group, in order.
    """

    shot_setup_id: uuid.UUID
    setup_name: str
    location_index: int
    shots: list[ShotDraft]


@dataclass
class TimelineEntryDraft:
    """One block on the Shoot Day chart.

    Attributes:
        entry_kind: A value `planner.timeline_entry.entry_kind` allows.
        title: Block title for activities, None for shot and setup blocks.
        start_minute_of_shoot_day: Start, in minutes after local midnight.
        end_minute_of_shoot_day: End, in minutes after local midnight.
        is_locked: True when the block cannot be moved.
        timeline_status: suggested or accepted.
        shot_id: The shot, for a shot block.
        shot_setup_id: The setup, for a setup block.
    """

    entry_kind: str
    title: str | None
    start_minute_of_shoot_day: int
    end_minute_of_shoot_day: int
    is_locked: bool
    timeline_status: str
    shot_id: uuid.UUID | None = None
    shot_setup_id: uuid.UUID | None = None


@dataclass
class NoteDraft:
    """One rich-text note on a plan.

    Attributes:
        title: Note title.
        paragraphs: The note body, one string per paragraph.
        created_at: When the note was written.
    """

    title: str
    paragraphs: list[str]
    created_at: datetime


@dataclass
class ReferenceFolderDraft:
    """One folder on a plan's mood board.

    Attributes:
        plan_reference_folder_id: New primary key.
        folder_name: Folder title, at most 60 characters.
    """

    plan_reference_folder_id: uuid.UUID
    folder_name: str


@dataclass
class ReferenceDraft:
    """One picture on a plan's mood board.

    Attributes:
        plan_reference_id: New primary key.
        folder_index: Position of its folder in the plan's folder list, or None for an unfiled picture.
        caption: Short note, at most 300 characters, possibly empty.
        tags: Cleaned tags: lowercase, at most 24 characters each, at most 8.
        image_width_px: Width of the stored JPEG.
        image_height_px: Height of the stored JPEG.
        image_bytes: The JPEG file.
    """

    plan_reference_id: uuid.UUID
    folder_index: int | None
    caption: str
    tags: list[str]
    image_width_px: int
    image_height_px: int
    image_bytes: bytes


@dataclass(frozen=True)
class ShootDaySlot:
    """A day the photographer shoots, and what kind of window the shoot gets.

    Attributes:
        shoot_date: The calendar day.
        window_kind: any, morning_only, evening_only or overlap_morning.
    """

    shoot_date: date
    window_kind: str


@dataclass(frozen=True)
class ShootWindow:
    """The clock span a shoot is booked for.

    Attributes:
        start_minute: Start, in minutes after local midnight.
        end_minute: End, in minutes after local midnight.
        time_of_day: Label stored on the shoot schedule: morning, afternoon,
            golden_hour, sunset or night. The app accepts only these five.
    """

    start_minute: int
    end_minute: int
    time_of_day: str


@dataclass(frozen=True)
class ShootChoices:
    """The decisions made before a plan's text is written.

    Attributes:
        theme: The kind of shoot.
        plan_status: approved, location_scouting, shoot_schedule or failed.
        place: Where the shoot happens.
        mood: A mood word that the request, description and shots share.
        client_name: The client's full name, or an empty string when there is none.
        participant_roles: Contacts on the plan, as (roster index, role).
        window: The booked clock span.
    """

    theme: ShootTheme
    plan_status: str
    place: PlaceChoice
    mood: str
    client_name: str
    participant_roles: list[tuple[int, str]]
    window: ShootWindow


@dataclass
class PlanDraft:
    """Everything the seed writes for one plan.

    Attributes:
        plan_id: New primary key of `planner.plan`.
        session_id: New primary key of the plan's session.
        shoot_schedule_id: New primary key of the shoot schedule row.
        theme: The kind of shoot.
        place: Where it happens.
        plan_status: A value `planner.plan.plan_status` allows.
        shoot_schedule_status: A value `planner.shoot_schedule.shoot_schedule_status` allows.
        is_archived: True when the photographer archived the plan.
        failure_reason: Why the plan failed, or None.
        plan_name: Title shown in the plans list.
        user_request: The sentence typed into the session.
        description_paragraphs: The plan description, one string per paragraph.
        created_at: When the plan was made.
        shoot_date: Day of the shoot, or None for a plan with no date yet.
        window_start_minute: Start of the shoot window in minutes after midnight, or None.
        window_end_minute: End of the shoot window, or None.
        time_of_day: Label such as morning or golden_hour, or None.
        photo_display_mode: Which hero photo the plan shows.
        ripple_shots: True when moving a shot moves the shots after it.
        shot_location_names: Names of the places inside the venue.
        setups: Setup groups with their shots.
        timeline_entries: Blocks of the Shoot Day chart.
        gear: The owned gear in the plan's kit, as (item_id, gear_type, display_name).
        participant_roles: Contacts on the plan, as (roster index, role).
        notes: Notes on the plan.
        reference_folders: Folders on the plan's mood board.
        references: Pictures on the plan's mood board.
        shot_reference_images: A reference picture for some shots, as shot id to JPEG bytes.
        custom_image_bytes: The plan's own hero photo as JPEG bytes, or None.
    """

    plan_id: uuid.UUID
    session_id: uuid.UUID
    shoot_schedule_id: uuid.UUID
    theme: ShootTheme
    place: PlaceChoice
    plan_status: str
    shoot_schedule_status: str
    is_archived: bool
    failure_reason: str | None
    plan_name: str
    user_request: str
    description_paragraphs: list[str]
    created_at: datetime
    shoot_date: date | None
    window_start_minute: int | None
    window_end_minute: int | None
    time_of_day: str | None
    photo_display_mode: str = "city"
    ripple_shots: bool = False
    shot_location_names: list[str] = field(default_factory=list)
    setups: list[SetupDraft] = field(default_factory=list)
    timeline_entries: list[TimelineEntryDraft] = field(default_factory=list)
    gear: list[tuple[uuid.UUID, str, str]] = field(default_factory=list)
    participant_roles: list[tuple[int, str]] = field(default_factory=list)
    notes: list[NoteDraft] = field(default_factory=list)
    reference_folders: list[ReferenceFolderDraft] = field(default_factory=list)
    references: list[ReferenceDraft] = field(default_factory=list)
    shot_reference_images: dict[uuid.UUID, bytes] = field(default_factory=dict)
    custom_image_bytes: bytes | None = None
