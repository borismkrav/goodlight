"""Shared models for a plan's shot list: the stored rows, the request bodies, and Claude's suggestions.

These are pure Pydantic models with no I/O. `Shot` is one row of
`planner.shot`, `ShotSetup` is one row of `planner.shot_setup`, and
`ShotLocation` is one row of `planner.shot_location`. A setup is one
arrangement of light, camera, and background that several shots share, and a
location is a place the photographer will shoot at, which setups are grouped
under. `ShotList` is what the Shots tab loads: the locations, the setups, and
the shots together. `NewShot`, `ShotUpdate`, `ShotStatusChange`,
`ShotCaptureStatusChange`, `NewShotSetup`, `ShotSetupUpdate`, `NewShotLocation`,
`ShotLocationUpdate`, and `ShotArrangement` are the bodies the
Shots tab sends. `ShotSuggestions` is what Claude passes to the
`suggest_shots` tool. The framing preset (`ShotType`) and the shoot-day progress
(`ShotCaptureStatus`) live here once, so the route, the tool, and the database
checks name the same rules. A shot holds creative data only: when it is
scheduled, and for how long, is stored in `planner.timeline_entry`, so no model
here has a start, an end, or a duration.
"""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    Field,
    StringConstraints,
    computed_field,
    model_validator,
)

# The framing of a shot. These are presets, not a standard: a photographer may
# leave the type empty. None means not chosen.
ShotType = Literal[
    "establishing",
    "wide",
    "full_length",
    "medium",
    "close_up",
    "detail",
]

# Whether the person has reviewed a shot Claude suggested. It is separate from
# `ShotCaptureStatus`, which is about taking the picture.
ShotStatus = Literal["suggested", "accepted", "removed"]

# How far a shot has got on the shoot day.
ShotCaptureStatus = Literal["planned", "captured", "skipped"]

# A title or a name with the spaces around it removed, at least one character
# long, so a blank title is a 422 and never reaches the database check.
ShotTitle = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
ShotDescription = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=500)
]
# A short note on how the subject stands, or how the shot is lit. Blank text is
# a 422, so "no note" is always None and never an empty string.
ShotPoseNote = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)
]
ShotLightingNote = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)
]
ShotSetupName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
]
ShotLocationName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]


class ArrangedShot(BaseModel):
    """The row `planner.arrange_shots` returns: the id of a shot the drag placed.

    The caller reads the whole list again for the display order, so the stored
    function returns only ids.

    Attributes:
        shot_id: A shot the saved layout placed in a setup and a position.
    """

    shot_id: UUID


class Shot(BaseModel):
    """One row from `planner.shot`: one shot on one plan's shot list.

    `reference_image_url` is computed here and not stored, so every route that
    returns a shot also tells the browser where its picture is. The address
    ends in the time the picture was stored, so a replacement picture gets a
    new address and the browser may cache each address for a year.

    The number the screen shows for a shot is not here. It is worked out from
    the order of the list, so dragging a shot never changes `shot_id`.

    Attributes:
        shot_id: The row's permanent id. It does not change when the shot is
            moved or renumbered.
        plan_id: The plan the shot is on.
        shot_setup_id: The setup the shot is in, or None when it is not in one.
        sequence: The shot's place inside its setup, counted from 1.
        title: What the shot is, such as `Skyline from the pier`.
        description: Framing and lens notes, or None.
        shot_type: The framing preset, or None when not chosen.
        pose: How the subject stands or moves, or None.
        lighting: How the shot is lit, or None.
        plan_gear_ids: The kit items planned for the shot, in the order the
            person picked them. Empty when none is planned.
        capture_status: How far the shot has got on the shoot day.
        captured_at: When the shot was marked `captured`, or None. It is kept
            apart from the planned times, so capturing never rewrites a plan.
        shot_status: `suggested` (Claude proposed it), `accepted` (it is on
            the list), or `removed` (the person dropped it).
        reference_image_updated_at: When the reference picture was last
            stored, or None when the shot has no picture.
        created_at: When the row was added.
        reference_image_url: The address the browser loads the picture from,
            or None when the shot has no picture.
    """

    shot_id: UUID
    plan_id: UUID
    shot_setup_id: UUID | None
    sequence: int
    title: str
    description: str | None
    shot_type: ShotType | None
    pose: str | None
    lighting: str | None
    plan_gear_ids: list[UUID]
    capture_status: ShotCaptureStatus
    captured_at: datetime | None
    shot_status: ShotStatus
    reference_image_updated_at: datetime | None
    created_at: datetime

    @computed_field
    @property
    def reference_image_url(self) -> str | None:
        """Build the address the browser's `<img>` tag loads, or None without a picture.

        This is the path of
        `GET /api/plans/{plan_id}/shots/{shot_id}/reference-image` with the
        time the picture was stored, in milliseconds, as the `v` value,
        because that route tells the browser to cache the image for a year.
        The `/api` prefix is the one `backend/main.py` mounts every router
        under.
        """
        if self.reference_image_updated_at is None:
            return None
        image_version_ms = int(self.reference_image_updated_at.timestamp() * 1000)
        return (
            f"/api/plans/{self.plan_id}/shots/{self.shot_id}"
            f"/reference-image?v={image_version_ms}"
        )


class ShotReferenceImage(BaseModel):
    """One row from `planner.shot_reference_image`: the picture of a shot.

    Only `GET /api/plans/{plan_id}/shots/{shot_id}/reference-image` reads this
    model, so the image bytes leave the database only when a browser shows the
    card.

    Attributes:
        shot_id: The shot the picture belongs to.
        image_bytes: The picture as a JPEG file.
        updated_at: When the picture was stored.
    """

    shot_id: UUID
    image_bytes: bytes
    updated_at: datetime


class ShotLocation(BaseModel):
    """One row from `planner.shot_location`: one location on one plan's shot list.

    A location is a place the photographer will shoot at, such as `Rooftop`. It
    may hold no setup yet. The number the screen shows ("Location 01") is
    worked out from the location's place in the list and is not stored here.

    Attributes:
        shot_location_id: The row's permanent id.
        plan_id: The plan the location is on.
        sequence: The location's place on the list, counted from 1.
        location_name: The name the person gave the place, such as `Rooftop`.
        created_at: When the row was added.
    """

    shot_location_id: UUID
    plan_id: UUID
    sequence: int
    location_name: str
    created_at: datetime


class ShotSetup(BaseModel):
    """One row from `planner.shot_setup`: one setup on one plan's shot list.

    The letter the screen shows ("Setup A") is worked out from the setup's
    place in the list and is not stored here.

    Attributes:
        shot_setup_id: The row's permanent id.
        plan_id: The plan the setup is on.
        shot_location_id: The location the setup is under, or None when it has
            no location. The place's name is on that `ShotLocation`.
        sequence: The setup's place on the list, counted from 1. The list shows
            setups location by location, so it orders the setups of one
            location.
        setup_name: What the person calls the arrangement, such as
            `Natural light`.
        created_at: When the row was added.
    """

    shot_setup_id: UUID
    plan_id: UUID
    shot_location_id: UUID | None
    sequence: int
    setup_name: str
    created_at: datetime


class ShotList(BaseModel):
    """What the Shots tab loads: the plan's locations, the setups in them, and the shots.

    All three lists are in display order. The setups follow the locations (the
    setups of the first location, then the next, then the setups with no
    location), and the shots follow the setups, with the shots that are not in
    a setup last, so the tab numbers the shots by walking `shots` from the top.

    Attributes:
        locations: The plan's locations, in list order.
        setups: The plan's setups, in display order.
        shots: The suggested and accepted shots, in display order.
    """

    locations: list[ShotLocation]
    setups: list[ShotSetup]
    shots: list[Shot]


class NewShot(BaseModel):
    """The body of the request that adds one shot to a plan's list.

    Attributes:
        title: What the shot is.
        description: Framing and lens notes.
        shot_setup_id: The setup to put the shot in, or None for no setup. It
            must be a setup of the same plan.
        shot_type: The framing preset, or None.
        pose: How the subject stands or moves, or None.
        lighting: How the shot is lit, or None.
        plan_gear_ids: The kit items planned for the shot. Each must be an
            accepted or suggested item of the same plan's kit list, not a
            removed one. Empty for no kit item.
    """

    title: ShotTitle
    description: ShotDescription | None = None
    shot_setup_id: UUID | None = None
    shot_type: ShotType | None = None
    pose: ShotPoseNote | None = None
    lighting: ShotLightingNote | None = None
    plan_gear_ids: list[UUID] = Field(default_factory=list)


class ShotUpdate(BaseModel):
    """The body of the request that edits a shot. Only the fields sent change.

    A field that is left out keeps its stored value, and a field sent as null
    clears it. The service tells the two apart with `model_fields_set`, so
    "clear the pose" and "do not touch the pose" are different requests.

    Attributes:
        title: The new title. It cannot be cleared.
        description: The new notes, or None to clear them.
        shot_setup_id: The new setup, or None to take the shot out of its
            setup. A shot moved to another setup goes to the end of it. When
            that setup is on the shoot day, the shot's block moves to the end
            of the setup's block (or is added there) and the setup grows.
        shot_type: The new framing preset, or None to clear it.
        pose: The new pose note, or None to clear it.
        lighting: The new lighting note, or None to clear it.
        plan_gear_ids: The new kit items, replacing the stored list. An empty
            list clears them. Null is refused, because "no kit items" is the
            empty list.
    """

    title: ShotTitle | None = None
    description: ShotDescription | None = None
    shot_setup_id: UUID | None = None
    shot_type: ShotType | None = None
    pose: ShotPoseNote | None = None
    lighting: ShotLightingNote | None = None
    plan_gear_ids: list[UUID] = Field(default_factory=list)


class ShotStatusChange(BaseModel):
    """The body of the request that accepts, dismisses, or removes a shot.

    Attributes:
        shot_status: The status to set.
    """

    shot_status: ShotStatus


class ShotCaptureStatusChange(BaseModel):
    """The body of the request that sets how far a shot has got on the shoot day.

    Attributes:
        capture_status: The capture status to set.
    """

    capture_status: ShotCaptureStatus


class NewShotSetup(BaseModel):
    """The body of the request that adds a setup at the end of the plan's list.

    Attributes:
        setup_name: What the arrangement is called, such as `Natural light`.
        shot_location_id: The location to put the setup under, or None for no
            location. It must be a location of the same plan.
    """

    setup_name: ShotSetupName
    shot_location_id: UUID | None = None


class ShotSetupUpdate(BaseModel):
    """The body of the request that edits a setup. Only the fields sent change.

    A field that is left out keeps its stored value, and `shot_location_id` sent
    as null takes the setup out of its location. The service tells the two
    apart with `model_fields_set`.

    Attributes:
        setup_name: The new name. It cannot be cleared.
        shot_location_id: The location to move the setup to, or None for no
            location. It must be a location of the same plan.
    """

    setup_name: ShotSetupName | None = None
    shot_location_id: UUID | None = None


class NewShotLocation(BaseModel):
    """The body of the request that adds a location at the end of the plan's list.

    Attributes:
        location_name: The name of the place, such as `Rooftop`.
    """

    location_name: ShotLocationName


class ShotLocationUpdate(BaseModel):
    """The body of the request that renames a location.

    Attributes:
        location_name: The new name. A location always has a name, so it is
            required.
    """

    location_name: ShotLocationName


class ShotGroupArrangement(BaseModel):
    """One group of shots on the screen, in the order the person left them.

    Attributes:
        shot_setup_id: The setup the group belongs to, or None for the group
            of shots that are not in a setup.
        shot_ids: The ids of the shots in the group, top to bottom and left to
            right.
    """

    shot_setup_id: UUID | None
    shot_ids: list[UUID]


class LocationGroupArrangement(BaseModel):
    """One location on the screen with the setups under it, in the order the person left them.

    Attributes:
        shot_location_id: The location the setups are under, or None for the
            group of setups that have no location.
        setup_ids: The ids of the setups under the location, top to bottom.
    """

    shot_location_id: UUID | None
    setup_ids: list[UUID]


class ShotArrangement(BaseModel):
    """The body of the request that saves a drag: the new order of everything on the list.

    One request carries the order of the locations, the setups under each
    location, and the shots in each setup, because a drag changes more than one
    group at once (a shot moved into another setup changes two groups, and a
    setup moved to another location changes the location of the setup and the
    order of two locations' setups). Saving them together means the list is
    never left half-moved.

    Attributes:
        location_groups: One group for each location, in their new order, plus
            one for the setups that have no location. Each group holds the ids
            of its setups in their new order.
        shot_groups: One group for each setup, plus one for the shots that are
            not in a setup.
    """

    location_groups: list[LocationGroupArrangement]
    shot_groups: list[ShotGroupArrangement]


class ShotSuggestion(BaseModel):
    """One shot Claude suggests, as it passes it to `suggest_shots`.

    Claude never sees ids. Kit items are named, and the service finds the rows.

    Attributes:
        title: What the shot is, such as `Skyline from the pier`.
        description: Framing and lens notes, one or two sentences.
        shot_type: The framing of the shot, or None when it is not clear.
        pose: How the subject should stand or move, or None.
        lighting: How the shot should be lit, or None.
        gear_display_names: The names of the kit items planned for the shot,
            each copied exactly from `get_shot_context`. Empty when no kit
            item is needed.
        shot_setup_name: The setup the shot goes in, such as `Natural light`,
            or None to leave the shot ungrouped. A name already on the list
            reuses that setup. A new name adds a setup.
        shot_location_name: The location of the setup, such as `Rooftop`. It
            is used when the setup is new, and only with a `shot_setup_name`.
        reason: One short sentence on why the shot suits this shoot, which
            Claude says to the person in its reply.
    """

    title: ShotTitle
    description: ShotDescription | None = None
    shot_type: ShotType | None = None
    pose: ShotPoseNote | None = None
    lighting: ShotLightingNote | None = None
    gear_display_names: list[Annotated[str, Field(max_length=120)]] = Field(
        default_factory=list, max_length=10
    )
    shot_setup_name: ShotSetupName | None = None
    shot_location_name: ShotLocationName | None = None
    reason: str = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def check_location_comes_with_a_setup(self) -> "ShotSuggestion":
        """Reject a location with no setup, because a shot sits under a location only through its setup."""
        if self.shot_location_name is not None and self.shot_setup_name is None:
            raise ValueError("A shot_location_name needs a shot_setup_name.")
        return self


class ShotSuggestions(BaseModel):
    """The arguments of the `suggest_shots` tool.

    Attributes:
        suggestions: The shots to suggest, at most ten.
    """

    suggestions: list[ShotSuggestion] = Field(min_length=1, max_length=10)
