"""Shared models for photography gear: the catalog, a person's gear, and gear cards.

These are pure Pydantic models with no I/O. They describe the catalog rows
(`Mount`, `MountAlias`, `Camera`, `Lens`, `MountAdapter`) and the scored search results
(`CameraMatch`, `LensMatch`), the gear a person owns (`PersonGear`, and
`OwnedCamera`, `OwnedLens`, `OwnedMountAdapter` grouped in `OwnedGear`), the
Gear screen's view of that gear (`GearInventory`, which adds the
`CameraLensFit` rows that say which lens fits which body), the person
(`Person`), their profile photo (`PersonPhoto`), the cities offered while
they type their city (`CitySuggestion`), the gear Claude passes to the
`save_gear` tool (`GearMentions` and the three mention models), and the card
a session shows for each item (`GearProposal` with its `GearCardDetails`). The rules that hold
for any caller, such as which fields a new catalog record needs, live on the
models so `GearReviewService` and `GearService` read them from one place.
"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, computed_field, field_validator

from backend.schemas.text_comparison import normalize_text_for_comparison

RecordStatus = Literal["pending", "accepted"]
RecordSource = Literal["lensfun", "user_submitted"]
GearType = Literal["camera", "lens", "mount_adapter"]
PersonLevel = Literal["beginner", "hobbyist", "mid", "professional"]
# The color theme a person picked. `system` follows the light or dark setting
# of their operating system. See `Person.theme_preference`.
ThemePreference = Literal["system", "light", "dark"]
# The font a person picked for the app's text. `system` uses the operating
# system's own font. See `Person.font_preference`.
FontPreference = Literal[
    "geist",
    "inter",
    "ibm_plex_sans",
    "atkinson_hyperlegible",
    "space_grotesk",
    "lexend",
    "nunito",
    "quicksand",
    "josefin_sans",
    "bricolage_grotesque",
    "dm_mono",
    "geist_mono",
    "playfair_display",
    "fraunces",
    "lora",
    "roboto_slab",
    "shantell_sans",
    "playpen_sans",
    "caveat",
    "system",
]
# The scale the app shows temperatures in. See `Person.temperature_unit`.
TemperatureUnit = Literal["celsius", "fahrenheit"]
# The system the app shows distances and speeds in: kilometers with km/h, or
# miles with mph. See `Person.distance_unit`.
DistanceUnit = Literal["kilometers", "miles"]
# What a gear card offers and what happened to it. See `GearProposal`.
GearCardState = Literal[
    "save_offered",
    "saved",
    "unarchive_offered",
    "unarchived",
    "already_owned",
]

PersonGenre = Literal[
    "portrait",
    "fashion",
    "editorial",
    "lifestyle",
    "wildlife",
    "nature",
    "landscapes",
    "sky",
]


# Words that people add to a mount's name without changing which mount it is:
# "Sony E-mount" is `Sony E`, and "Micro 4/3 System" is the same as "Micro 4/3".
MOUNT_NAME_FILLER_WORDS = frozenset({"mount", "system"})


def normalize_mount_name_key(*, mount_name: str) -> str:
    """Return the key two spellings of one mount share, such as `sony e` for "Sony E-mount".

    `GearReviewService` compares the mount a person names with the catalog's
    mount names and aliases by this key. The key is `normalize_text_for_comparison`
    without the words in `MOUNT_NAME_FILLER_WORDS`, so case, punctuation, and
    the words "mount" and "system" do not stop a match. Every other
    difference, such as "MFT" for `Micro 4/3 System`, needs a row in
    `gear.mount_alias`.

    Args:
        mount_name: A mount name as a person, Claude, or Lensfun wrote it.
    """
    normalized_words = normalize_text_for_comparison(text=mount_name).split()
    meaningful_words = [
        word for word in normalized_words if word not in MOUNT_NAME_FILLER_WORDS
    ]
    return " ".join(meaningful_words)


class Mount(BaseModel):
    """One lens mount row from `gear.mount`.

    Attributes:
        mount_id: The id the database generated.
        mount_name: The name shown to a person, such as `Canon RF`.
        record_status: `accepted` for catalog rows, `pending` for a row a
            person added that nobody has reviewed.
        record_source: `lensfun` for the seeded catalog, `user_submitted`
            for a row added when a person saved gear the catalog did not have.
        created_at: When the row was inserted.
    """

    mount_id: UUID
    mount_name: str
    record_status: RecordStatus
    record_source: RecordSource
    created_at: datetime


class MountAlias(BaseModel):
    """One row of `gear.list_mount_aliases`: another name of a catalog mount.

    Attributes:
        alias_name: The other name, such as `MFT`.
        mount_name: The catalog name it means, such as `Micro 4/3 System`.
    """

    alias_name: str
    mount_name: str


class Camera(BaseModel):
    """One camera body from `gear.camera`, with the name of its mount.

    Attributes:
        item_id: The id shared with the matching `gear.item` row.
        maker: The manufacturer, such as `Canon`.
        model: The model name, such as `EOS R5`.
        model_aliases: Other names for the same body.
        mount_id: The mount the body accepts lenses on.
        mount_name: The name of that mount.
        crop_factor: Sensor size relative to full frame: 1 for full frame.
        record_status: `accepted` or `pending`.
        record_source: `lensfun` or `user_submitted`.
    """

    item_id: UUID
    maker: str
    model: str
    model_aliases: list[str] = Field(default_factory=list)
    mount_id: UUID
    mount_name: str
    crop_factor: float
    record_status: RecordStatus
    record_source: RecordSource

    @property
    def display_name(self) -> str:
        """The maker and model as one name, such as `Canon EOS R5`."""
        return f"{self.maker} {self.model}"


class Lens(BaseModel):
    """One lens in one mount from `gear.lens`, with the name of its mount.

    Attributes:
        item_id: The id shared with the matching `gear.item` row.
        maker: The manufacturer, such as `Sigma`.
        model: The model name, such as `35mm f/1.4 DG HSM Art`.
        model_aliases: Other names for the same lens.
        mount_id: The mount the lens attaches to.
        mount_name: The name of that mount.
        crop_factor: The sensor size the lens was designed or measured for,
            or null when unknown.
        focal_length_min_mm: The shortest focal length.
        focal_length_max_mm: The longest focal length, equal to the shortest
            for a prime lens.
        max_aperture: The smallest f-number.
        filter_thread_mm: The diameter of the front filter thread, such as
            82. Null for every lens until the catalog has a source for it.
        record_status: `accepted` or `pending`.
        record_source: `lensfun` or `user_submitted`.
    """

    item_id: UUID
    maker: str
    model: str
    model_aliases: list[str] = Field(default_factory=list)
    mount_id: UUID
    mount_name: str
    crop_factor: float | None = None
    focal_length_min_mm: float
    focal_length_max_mm: float
    max_aperture: float
    filter_thread_mm: float | None = None
    record_status: RecordStatus
    record_source: RecordSource

    @property
    def display_name(self) -> str:
        """The maker and model as one name, such as `Sigma 35mm f/1.4 DG HSM Art`."""
        return f"{self.maker} {self.model}"


class MountAdapter(BaseModel):
    """One lens mount adapter from `gear.mount_adapter`, with both mount names.

    Attributes:
        item_id: The id shared with the matching `gear.item` row.
        maker: The manufacturer, or null when the person did not say.
        model: The product name, or null when the person did not say.
        from_mount_id: The mount of the lens side.
        from_mount_name: The name of that mount.
        to_mount_id: The mount of the camera body side.
        to_mount_name: The name of that mount.
        focal_multiplier: 1 for a plain adapter, below 1 for an adapter
            with optics that widens the view.
        keeps_autofocus: True when autofocus works through the adapter,
            false when it does not, null when it is not known.
        record_status: `accepted` or `pending`.
        record_source: `lensfun` or `user_submitted`.
    """

    item_id: UUID
    maker: str | None = None
    model: str | None = None
    from_mount_id: UUID
    from_mount_name: str
    to_mount_id: UUID
    to_mount_name: str
    focal_multiplier: float = 1.0
    keeps_autofocus: bool | None = None
    record_status: RecordStatus
    record_source: RecordSource

    @property
    def display_name(self) -> str:
        """A name for the adapter, such as `Metabones Canon EF to Sony E adapter`."""
        product_name = " ".join(
            name_part for name_part in (self.maker, self.model) if name_part
        )
        route = f"{self.from_mount_name} to {self.to_mount_name} adapter"
        return f"{product_name} {route}".strip()


class CameraMatch(Camera):
    """A catalog camera found by name, with how closely the name matched.

    Attributes:
        match_score: From 0 to 1. 1 means the searched text equals a stored
            name ignoring case.
    """

    match_score: float


class LensMatch(Lens):
    """A catalog lens found by name, with how closely the name matched.

    Attributes:
        match_score: From 0 to 1. 1 means the searched text equals a stored
            name ignoring case.
    """

    match_score: float


class OwnedCamera(Camera):
    """A camera body a person owns.

    Attributes:
        quantity: How many copies the person owns.
        is_default: True when this is the person's default camera body.
        is_archived: True after the person archived it. An archived body is
            treated as not owned.
    """

    quantity: int
    is_default: bool
    is_archived: bool


class OwnedLens(Lens):
    """A lens a person owns.

    Attributes:
        quantity: How many copies the person owns.
        is_default: True when this is the person's default lens.
        is_archived: True after the person archived it. An archived lens is
            treated as not owned.
    """

    quantity: int
    is_default: bool
    is_archived: bool


class OwnedMountAdapter(MountAdapter):
    """A mount adapter a person owns.

    Attributes:
        quantity: How many copies the person owns.
        is_default: True when this is the person's default adapter.
        is_archived: True after the person archived it. An archived adapter
            is treated as not owned.
    """

    quantity: int
    is_default: bool
    is_archived: bool


class OwnedGear(BaseModel):
    """Everything one person owns, grouped by kind, archived items included.

    Archived items are kept in the lists because the Gear screen shows them
    greyed out. Code that needs only the gear in use filters on `is_archived`.

    Attributes:
        cameras: The camera bodies.
        lenses: The lenses.
        mount_adapters: The adapters.
    """

    cameras: list[OwnedCamera] = Field(default_factory=list)
    lenses: list[OwnedLens] = Field(default_factory=list)
    mount_adapters: list[OwnedMountAdapter] = Field(default_factory=list)


class CameraLensFit(BaseModel):
    """One owned lens that can be mounted on one owned camera body.

    The Gear screen marks a lens as native, adapted, or incompatible for the
    body the person selected. Python works the rule out once
    (`find_camera_lens_fits`) and sends the result, so the screen does not
    re-implement the mount rule.

    Attributes:
        camera_item_id: The camera body.
        lens_item_id: The lens that fits it.
        mount_adapter_item_ids: The owned adapters that put this lens on this
            body. Empty when the lens has the body's own mount and needs no
            adapter.
    """

    camera_item_id: UUID
    lens_item_id: UUID
    mount_adapter_item_ids: list[UUID] = Field(default_factory=list)


class GearInventory(OwnedGear):
    """Everything one person owns, plus which lens fits which body.

    This is what `GET /gear/inventory` returns for the Gear screen.

    Attributes:
        camera_lens_fits: One row per body and lens pair that can be mounted.
            Archived items are left out, because they count as not owned.
    """

    camera_lens_fits: list[CameraLensFit] = Field(default_factory=list)


class PersonGear(BaseModel):
    """One row from `planner.person_gear`: a person owns some copies of one item.

    Attributes:
        person_id: The owner.
        item_id: The catalog item in `gear.item`.
        gear_type: `camera`, `lens`, or `mount_adapter`, copied from
            `gear.item` so the database can allow one default per type.
        quantity: How many copies the person owns.
        is_default: True when this is the person's default item of its type.
        is_archived: True after the person archived the item.
        created_at: When the row was first stored.
    """

    person_id: UUID
    item_id: UUID
    gear_type: GearType
    quantity: int
    is_default: bool
    is_archived: bool
    created_at: datetime


class OwnedGearUsage(BaseModel):
    """How many plans and shots use one item of a person's gear, read before they archive it.

    Archiving an item also removes it from the kit list of every plan that
    lists it as owned, and from every shot that planned it, so the Gear screen
    asks first and tells the person how many plans and shots are affected.

    Attributes:
        plan_count: The person's plans that list the item on their kit list as
            an owned item.
        shot_count: The shots of those plans, not counting removed ones, that
            list the item.
    """

    plan_count: int
    shot_count: int


class CitySuggestion(BaseModel):
    """One city offered while a person types their city.

    The fields use Google's address component names, the same names the
    place cache and the shoot schedule use, so a home city and a shoot city
    are read the same way.

    Attributes:
        locality: The city or town name.
        administrative_area_level_1: The state or province, or an empty
            string when the source has none.
        country: The country name.
    """

    locality: str
    administrative_area_level_1: str = ""
    country: str


class _BlankTextIsMissing(BaseModel):
    """Base class that treats a blank string as a missing fact.

    Claude sometimes sends "" for a field the person did not mention. A
    later search would treat that as a real name. Null means "the person did
    not say this", so the three mention models inherit this rule.
    """

    @field_validator("*", mode="before")
    @classmethod
    def blank_text_is_missing(cls, value: object) -> object:
        """Return None for a blank string and the value otherwise."""
        if isinstance(value, str) and value.strip() == "":
            return None
        return value


class CameraMention(_BlankTextIsMissing):
    """A camera body the person mentioned, as Claude copied it from the session.

    Every field is optional because the person may not have said it. The
    fields mirror the columns of `gear.camera`, so an unmatched mention can
    become a new catalog row without a translation step.

    Attributes:
        maker: The manufacturer, such as `Canon`.
        model: The model name, such as `EOS R5`.
        mount_name: The lens mount of the body, such as `Canon RF`.
        crop_factor: Sensor size relative to full frame: 1 for full frame,
            about 1.5 for APS-C, 2 for Micro Four Thirds.
        quantity: How many of this body the person owns.
    """

    maker: str | None = Field(default=None, description="Manufacturer, such as Canon.")
    model: str | None = Field(default=None, description="Model name without the maker, such as EOS R5.")
    mount_name: str | None = Field(default=None, description="Lens mount of the body. Use a known mount name.")
    crop_factor: float | None = Field(default=None, gt=0, description="Sensor crop factor: 1 for full frame, about 1.5 for APS-C, 2 for Micro Four Thirds.")
    quantity: int | None = Field(default=None, ge=1, description="How many the person owns. Null when not stated.")

    @property
    def search_text(self) -> str:
        """The maker and model joined, used to search the catalog."""
        return " ".join(name_part for name_part in (self.maker, self.model) if name_part)

    @property
    def display_name(self) -> str:
        """The maker and model, or a placeholder when neither was stated."""
        return self.search_text or "a camera body with no name"

    def missing_catalog_fields(self) -> list[str]:
        """List the facts a new `gear.camera` row needs that are still null.

        Returns:
            Field names in a stable order. Empty means the row can be stored.
        """
        required_values = {
            "maker": self.maker,
            "model": self.model,
            "mount_name": self.mount_name,
            "crop_factor": self.crop_factor,
        }
        return [
            field_name
            for field_name, field_value in required_values.items()
            if field_value is None
        ]


class LensMention(_BlankTextIsMissing):
    """A lens the person mentioned, as Claude copied it from the session.

    Every field is optional because the person may not have said it. The
    fields mirror the columns of `gear.lens`.

    Attributes:
        maker: The manufacturer, such as `Sigma`.
        model: The model name, such as `35mm f/1.4 DG HSM Art`.
        mount_name: The mount the lens attaches to, such as `Canon EF`.
        crop_factor: The sensor size the lens was designed for, when known.
        focal_length_min_mm: The shortest focal length in millimetres.
        focal_length_max_mm: The longest focal length in millimetres.
        max_aperture: The smallest f-number, such as 1.4.
        quantity: How many of this lens the person owns.
    """

    maker: str | None = Field(default=None, description="Manufacturer, such as Sigma.")
    model: str | None = Field(default=None, description="Model name without the maker.")
    mount_name: str | None = Field(default=None, description="Mount the lens attaches to. Null when the person did not say and the lens is sold in several mounts.")
    crop_factor: float | None = Field(default=None, gt=0, description="Crop factor of the sensor the lens was designed for, when known.")
    focal_length_min_mm: float | None = Field(default=None, gt=0, description="Shortest focal length in millimetres.")
    focal_length_max_mm: float | None = Field(default=None, gt=0, description="Longest focal length in millimetres. Equal to the shortest for a prime lens.")
    max_aperture: float | None = Field(default=None, gt=0, description="Smallest f-number, such as 1.4 for f/1.4.")
    quantity: int | None = Field(default=None, ge=1, description="How many the person owns. Null when not stated.")

    @property
    def search_text(self) -> str:
        """The maker and model joined, used to search the catalog."""
        return " ".join(name_part for name_part in (self.maker, self.model) if name_part)

    @property
    def display_name(self) -> str:
        """The maker and model, or a placeholder when neither was stated."""
        return self.search_text or "a lens with no name"

    def missing_catalog_fields(self) -> list[str]:
        """List the facts a new `gear.lens` row needs that are still null.

        Returns:
            Field names in a stable order. Empty means the row can be stored.
        """
        required_values = {
            "maker": self.maker,
            "model": self.model,
            "mount_name": self.mount_name,
            "focal_length_min_mm": self.focal_length_min_mm,
            "focal_length_max_mm": self.focal_length_max_mm,
            "max_aperture": self.max_aperture,
        }
        return [
            field_name
            for field_name, field_value in required_values.items()
            if field_value is None
        ]


class MountAdapterMention(_BlankTextIsMissing):
    """A lens mount adapter the person mentioned, as Claude copied it.

    Attributes:
        maker: The manufacturer, or null when the person did not say.
        model: The product name, or null when the person did not say.
        from_mount_name: The mount of the lens that attaches to the adapter.
        to_mount_name: The mount of the camera body the adapter attaches to.
        focal_multiplier: 1 for a plain adapter, below 1 for one with optics.
        keeps_autofocus: Whether autofocus works through the adapter.
        quantity: How many of this adapter the person owns.
    """

    maker: str | None = Field(default=None, description="Manufacturer, when stated.")
    model: str | None = Field(default=None, description="Product name, when stated.")
    from_mount_name: str | None = Field(default=None, description="Mount of the lens that goes on the adapter, such as Canon EF.")
    to_mount_name: str | None = Field(default=None, description="Mount of the camera body the adapter goes on, such as Sony E.")
    focal_multiplier: float | None = Field(default=None, gt=0, description="1 for a plain adapter, about 0.71 for a speed booster. Null when not stated.")
    keeps_autofocus: bool | None = Field(default=None, description="True when autofocus works through the adapter. Null when not stated.")
    quantity: int | None = Field(default=None, ge=1, description="How many the person owns. Null when not stated.")

    @property
    def display_name(self) -> str:
        """A name for the adapter built from what the person said."""
        product_name = " ".join(
            name_part for name_part in (self.maker, self.model) if name_part
        )
        if self.from_mount_name and self.to_mount_name:
            route = f"{self.from_mount_name} to {self.to_mount_name} adapter"
        else:
            route = "mount adapter"
        return f"{product_name} {route}".strip()

    def missing_catalog_fields(self) -> list[str]:
        """List the facts a new `gear.mount_adapter` row needs that are still null.

        Returns:
            Field names in a stable order. Empty means the row can be stored.
        """
        required_values = {
            "from_mount_name": self.from_mount_name,
            "to_mount_name": self.to_mount_name,
        }
        return [
            field_name
            for field_name, field_value in required_values.items()
            if field_value is None
        ]


class GearMentions(BaseModel):
    """The gear the person named in their latest message: the `save_gear` arguments.

    Claude passes only the items of the newest message, not the whole session,
    so an item saved earlier is not offered again because an old message
    still mentions it. When `save_gear` reports a missing fact, Claude asks
    the person and calls the tool again with the item and the answer.

    Attributes:
        cameras: Camera bodies the person mentioned.
        lenses: Lenses the person mentioned.
        mount_adapters: Mount adapters the person mentioned.
    """

    cameras: list[CameraMention] = Field(default_factory=list)
    lenses: list[LensMention] = Field(default_factory=list)
    mount_adapters: list[MountAdapterMention] = Field(default_factory=list)


class GearCardDetails(BaseModel):
    """What one gear card shows, and what Save stores for a product not in the catalog.

    One shape serves cameras, lenses, and adapters, so the session screen draws
    every card from the same fields. A field that does not apply to the gear
    type is null, such as `max_aperture` on a camera. For a catalog item the
    values are copied from the catalog when the card is made. For a product
    the catalog does not have, they are the facts the person gave, and Save
    adds the product to the catalog from them.

    Attributes:
        display_name: The name the card shows, such as `Sony ILCE-7M4`.
        maker: The manufacturer, or null for an adapter with no stated maker.
        model: The product name, or null for an adapter with no stated name.
        mount_name: The mount of a camera or lens, or the lens side of an adapter.
        to_mount_name: The body side of an adapter, else null.
        crop_factor: The sensor crop factor of a camera, or of the sensor a
            lens was designed for.
        focal_length_min_mm: The shortest focal length of a lens.
        focal_length_max_mm: The longest focal length of a lens.
        max_aperture: The smallest f-number of a lens.
        focal_multiplier: How an adapter changes the focal length, 1 for none.
        keeps_autofocus: Whether autofocus works through an adapter, or null.
    """

    display_name: str
    maker: str | None = None
    model: str | None = None
    mount_name: str | None = None
    to_mount_name: str | None = None
    crop_factor: float | None = None
    focal_length_min_mm: float | None = None
    focal_length_max_mm: float | None = None
    max_aperture: float | None = None
    focal_multiplier: float | None = None
    keeps_autofocus: bool | None = None


class GearProposal(BaseModel):
    """One row of `planner.gear_proposal`: a gear card shown in a session.

    A session message never changes a person's gear. `save_gear` stores one row
    per item, the session draws a card from it, and only the card's button
    changes `planner.person_gear`. The card reads its state from this row,
    because the state changes after the session message is stored.

    Attributes:
        gear_proposal_id: The id the database generated. The session message
            that places the card carries it in its payload.
        session_id: The session the card appears in.
        gear_type: `camera`, `lens`, or `mount_adapter`.
        item_id: The catalog item, or null for a product the catalog does not
            have until Save adds it.
        gear_details: What the card shows.
        card_state: `save_offered` (a Save button), `saved`,
            `unarchive_offered` (an Unarchive button for an archived item),
            `unarchived`, or `already_owned` (no button).
        quantity: The count the card starts at, or the count the person
            saved.
        created_at: When the card was stored.
        resolved_at: When a button was pressed, or null.
    """

    gear_proposal_id: UUID
    session_id: UUID
    gear_type: GearType
    item_id: UUID | None = None
    gear_details: GearCardDetails
    card_state: GearCardState
    quantity: int
    created_at: datetime
    resolved_at: datetime | None = None


class Person(BaseModel):
    """One row from the view `planner.persons`: a person, when their photo changed, and their session personality.

    `photo_url` is computed here instead of stored, so every route that
    returns a person also tells the browser where the avatar photo is. The
    URL ends in the photo's upload time, so a new upload gets a new URL and
    the browser cannot keep showing an old cached photo. The agent's name and
    the personality's avatar path are included for a similar reason: every
    session shows them next to each assistant reply, and they arrive with the
    person instead of needing a second request.

    Attributes:
        person_id: The id the database generated.
        first_name: Given name.
        last_name: Family name.
        preferred_name: The name the app uses to address the person.
        locality: City or town the person lives in, or null until they give it.
        administrative_area_level_1: State or province of that city, or null.
        country: Country of that city, or null.
        genres: Subjects the person likes to photograph. Empty when none.
        level: `beginner`, `hobbyist`, `mid`, or `professional`, or null
            when the person skipped the skill step.
        agent_archetype_id: The personality the session assistant speaks in for
            this person, a row of `planner.agent_archetype`. A new person
            starts with `production_assistant`.
        agent_name: The name the person gave the session assistant, shown above
            each assistant reply. Picking a personality sets it to that
            personality's name, and the person may rename it.
        agent_archetype_avatar_path: The path of that personality's avatar
            image, which the frontend serves from `public/agent-archetypes/`.
        theme_preference: The color theme the app uses for this person:
            `light`, `dark`, or `system` to follow their operating system. A
            new person starts on `system`.
        font_preference: The font the app draws its text in for this person,
            one of the `FontPreference` values; `system` is the operating
            system's own font. A new person starts on `nunito`.
        temperature_unit: The scale temperatures are shown in, `celsius` or
            `fahrenheit`. A new person starts on `celsius`.
        distance_unit: The system distances and speeds are shown in,
            `kilometers` (with km/h) or `miles` (with mph). It is separate
            from `temperature_unit` because some people mix them. A new
            person starts on `kilometers`.
        theme_primary_color: The primary accent color the person chose, as a
            lowercase `#rrggbb` hex value, or null to keep the app's built-in
            primary color. The frontend works out every shade of it.
        theme_secondary_color: The secondary accent color, chosen the same
            way as the primary color, or null.
        theme_tertiary_color: The tertiary accent color, chosen the same way
            as the primary color, or null.
        theme_neutral_color: The color that tints the backgrounds, text, and
            lines, chosen the same way as the primary color, or null. A new
            person has all four theme colors null.
        created_at: When the row was inserted.
        updated_at: When the person last saved their settings. Equal to
            `created_at` until the first save. A photo upload, a personality
            pick, a theme pick, a theme color pick, a font pick, and a units pick do not
            change it.
        photo_updated_at: When the profile photo was last uploaded, or null
            when the person has no photo.
        photo_url: The path the browser loads the photo from, or null when
            the person has no photo and the avatar shows initials.
    """

    person_id: UUID
    first_name: str
    last_name: str
    preferred_name: str
    locality: str | None = None
    administrative_area_level_1: str | None = None
    country: str | None = None
    genres: list[str] = Field(default_factory=list)
    level: PersonLevel | None = None
    agent_archetype_id: str
    agent_name: str
    agent_archetype_avatar_path: str
    theme_preference: ThemePreference
    font_preference: FontPreference
    temperature_unit: TemperatureUnit
    distance_unit: DistanceUnit
    theme_primary_color: str | None = None
    theme_secondary_color: str | None = None
    theme_tertiary_color: str | None = None
    theme_neutral_color: str | None = None
    created_at: datetime
    updated_at: datetime
    photo_updated_at: datetime | None = None

    @computed_field
    @property
    def photo_url(self) -> str | None:
        """Build the path of `GET /api/people/{person_id}/photo` with the upload time in it.

        The photo route tells the browser to cache the image for a year, so
        the `v` query value is what makes a new upload load: it is the upload
        time in milliseconds, and it changes on every upload. The `/api`
        prefix is the one `backend/main.py` mounts every router under.
        """
        if self.photo_updated_at is None:
            return None
        photo_version_ms = int(self.photo_updated_at.timestamp() * 1000)
        return f"/api/people/{self.person_id}/photo?v={photo_version_ms}"


class PersonPhoto(BaseModel):
    """One row from `planner.person_photo`: a person's profile photo.

    Only `GET /api/people/{person_id}/photo` reads this model, so the image
    bytes leave the database only when a browser shows the photo.

    Attributes:
        person_id: The person the photo belongs to.
        image_bytes: The photo as a square JPEG file.
        updated_at: When the photo was uploaded.
    """

    person_id: UUID
    image_bytes: bytes
    updated_at: datetime
