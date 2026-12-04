"""The database rows of the eval's one person and one plan, fixed in code.

The session agent eval runs the real tool handlers of `ToolRegistryService`,
so Claude reads the exact text production writes. The handlers read the plan
through services, and the services read rows from Postgres. The eval has no
database, so these are the rows those reads return: a cellist portrait in
Brooklyn on 2026-12-12 from 16:00 to 18:00, with an approved location, a
short kit list, two shots, and two mood board captions.

The ids are fixed numbers, so the same rows come back on every run. Only
`evals/session_agent_stand_in_services.py` reads this module, except for the
plan search rows, which a case can replace.
"""

from datetime import UTC, date, datetime, time
from uuid import UUID

from pydantic import BaseModel

from backend.schemas.gear_models import OwnedCamera, OwnedLens
from backend.schemas.models import (
    CachedLocality,
    Plan,
    PlanStatus,
    ShootLocation,
    ShootSchedule,
    ShootScheduleStatus,
)
from backend.schemas.plan_gear_models import PlanGear
from backend.schemas.plan_reference_models import PlanReference
from backend.schemas.plan_search_models import PlanSearchRow
from backend.schemas.shot_models import Shot, ShotLocation, ShotSetup

EVAL_PLAN_NAME = "Cellist Portraits in Brooklyn"
EVAL_PERSON_ID = UUID(int=1)
EVAL_PLAN_ID = UUID(int=2)
# When every eval row was stored. Rows need a time, and no rule reads it.
EVAL_ROWS_STORED_AT = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)

_FUJIFILM_X_MOUNT_ID = UUID(int=10)
_X_T5_ITEM_ID = UUID(int=11)
_XF_56MM_ITEM_ID = UUID(int=12)
_XF_16_55MM_ITEM_ID = UUID(int=13)
_PIER_SHOT_LOCATION_ID = UUID(int=20)
_BACKLIT_SETUP_ID = UUID(int=21)

EVAL_LOCALITY = CachedLocality(
    locality_id="eval-new-york",
    locality="New York",
    administrative_area_level_1="New York",
    country="United States",
    country_code="US",
    latitude=40.7128,
    longitude=-74.0060,
    provider="nominatim",
    retrieved_at=EVAL_ROWS_STORED_AT,
    timezone_name="America/New_York",
)

EVAL_SHOOT_SCHEDULE = ShootSchedule(
    subject="Portrait of a cellist",
    place_name="Brooklyn Bridge Park",
    sublocality="Brooklyn",
    locality="New York",
    country="United States",
    shoot_date=date(2026, 12, 12),
    window_start_local=time(16, 0),
    window_end_local=time(18, 0),
)

EVAL_PLAN = Plan(
    plan_id=EVAL_PLAN_ID,
    person_id=EVAL_PERSON_ID,
    created_at=EVAL_ROWS_STORED_AT,
    user_request="Moody winter portraits of a cellist in Brooklyn.",
    plan_name=EVAL_PLAN_NAME,
    plan_status="approved",
    shoot_schedule_id=UUID(int=3),
    shoot_schedule_status="confirmed",
    shoot_schedule=EVAL_SHOOT_SCHEDULE,
    shoot_schedule_location_id=UUID(int=4),
    shoot_location=ShootLocation(
        shoot_location_id=UUID(int=5),
        plan_id=EVAL_PLAN_ID,
        poi_id="eval-pier-1",
        location_name="Pier 1, Brooklyn Bridge Park",
        sublocality="Brooklyn",
        neighborhood="DUMBO",
        latitude=40.7021,
        longitude=-73.9969,
        created_at=EVAL_ROWS_STORED_AT,
    ),
    location_approved_at=EVAL_ROWS_STORED_AT,
    schedule_confirmed_at=EVAL_ROWS_STORED_AT,
    locality_id=EVAL_LOCALITY.locality_id,
    description_text=(
        "Moody winter portraits of a cellist for her album cover. She wants "
        "the bridge in the background and warm light on her face."
    ),
)

_OWNED_CAMERAS = [
    OwnedCamera(
        item_id=_X_T5_ITEM_ID,
        maker="Fujifilm",
        model="X-T5",
        mount_id=_FUJIFILM_X_MOUNT_ID,
        mount_name="Fujifilm X",
        crop_factor=1.5,
        record_status="accepted",
        record_source="lensfun",
        quantity=1,
        is_default=True,
        is_archived=False,
    ),
]

_OWNED_LENSES = [
    OwnedLens(
        item_id=_XF_56MM_ITEM_ID,
        maker="Fujifilm",
        model="XF 56mm F1.2 R WR",
        mount_id=_FUJIFILM_X_MOUNT_ID,
        mount_name="Fujifilm X",
        crop_factor=1.5,
        focal_length_min_mm=56,
        focal_length_max_mm=56,
        max_aperture=1.2,
        record_status="accepted",
        record_source="lensfun",
        quantity=1,
        is_default=True,
        is_archived=False,
    ),
    OwnedLens(
        item_id=_XF_16_55MM_ITEM_ID,
        maker="Fujifilm",
        model="XF 16-55mm F2.8 R LM WR",
        mount_id=_FUJIFILM_X_MOUNT_ID,
        mount_name="Fujifilm X",
        crop_factor=1.5,
        focal_length_min_mm=16,
        focal_length_max_mm=55,
        max_aperture=2.8,
        record_status="accepted",
        record_source="lensfun",
        quantity=1,
        is_default=False,
        is_archived=False,
    ),
]

_PLAN_GEAR_ROWS = [
    PlanGear(
        plan_gear_id=UUID(int=30),
        plan_id=EVAL_PLAN_ID,
        item_id=_X_T5_ITEM_ID,
        gear_type="camera",
        display_name="Fujifilm X-T5",
        gear_source="owned",
        rental_cost=None,
        rental_currency=None,
        plan_gear_status="accepted",
        created_at=EVAL_ROWS_STORED_AT,
    ),
    PlanGear(
        plan_gear_id=UUID(int=31),
        plan_id=EVAL_PLAN_ID,
        item_id=_XF_56MM_ITEM_ID,
        gear_type="lens",
        display_name="Fujifilm XF 56mm F1.2 R WR",
        gear_source="owned",
        rental_cost=None,
        rental_currency=None,
        plan_gear_status="accepted",
        created_at=EVAL_ROWS_STORED_AT,
    ),
]

_SHOT_LOCATIONS = [
    ShotLocation(
        shot_location_id=_PIER_SHOT_LOCATION_ID,
        plan_id=EVAL_PLAN_ID,
        sequence=1,
        location_name="Pier 1",
        created_at=EVAL_ROWS_STORED_AT,
    ),
]

_SHOT_SETUPS = [
    ShotSetup(
        shot_setup_id=_BACKLIT_SETUP_ID,
        plan_id=EVAL_PLAN_ID,
        shot_location_id=_PIER_SHOT_LOCATION_ID,
        sequence=1,
        setup_name="Backlit sunset",
        created_at=EVAL_ROWS_STORED_AT,
    ),
]


def _build_accepted_shot(*, shot_number: int, title: str) -> Shot:
    """Return an accepted, still planned shot in the backlit setup.

    Args:
        shot_number: The shot's place in the setup, from 1. It also makes
            the shot's id.
        title: The shot's title.

    Returns:
        The shot row.
    """
    return Shot(
        shot_id=UUID(int=40 + shot_number),
        plan_id=EVAL_PLAN_ID,
        shot_setup_id=_BACKLIT_SETUP_ID,
        sequence=shot_number,
        title=title,
        description=None,
        shot_type=None,
        pose=None,
        lighting=None,
        plan_gear_ids=[],
        capture_status="planned",
        captured_at=None,
        shot_status="accepted",
        reference_image_updated_at=None,
        created_at=EVAL_ROWS_STORED_AT,
    )


_SHOTS = [
    _build_accepted_shot(shot_number=1, title="Cellist Against Skyline"),
    _build_accepted_shot(shot_number=2, title="Bow Detail at Sunset"),
]


def _build_unsorted_reference(
    *, sort_position: int, caption: str
) -> PlanReference:
    """Return a mood board picture with a caption and no folder or tags.

    Args:
        sort_position: The picture's place on the board, from 1. It also
            makes the picture's id.
        caption: The caption the person wrote.

    Returns:
        The reference row.
    """
    return PlanReference(
        plan_reference_id=UUID(int=50 + sort_position),
        plan_id=EVAL_PLAN_ID,
        plan_reference_folder_id=None,
        caption=caption,
        tags=[],
        original_file_name=f"reference-{sort_position}.jpg",
        source_url="",
        image_width_px=1200,
        image_height_px=1600,
        sort_position=sort_position,
        image_stored_at=EVAL_ROWS_STORED_AT,
        created_at=EVAL_ROWS_STORED_AT,
        updated_at=EVAL_ROWS_STORED_AT,
    )


_PLAN_REFERENCES = [
    _build_unsorted_reference(
        sort_position=1,
        caption="Cellist in a long coat on a pier at dusk, warm backlight.",
    ),
    _build_unsorted_reference(
        sort_position=2,
        caption="Close-up of hands on the bow, shallow depth of field.",
    ),
]

# The rows each list stored function returns, by its name. The services the
# tool handlers call read these through `EvalDbService`. An empty list is a
# list the plan has nothing in yet, such as the Shoot Day schedule.
EVAL_ROWS_BY_STORED_FUNCTION: dict[str, list[BaseModel]] = {
    "planner.list_person_cameras": list(_OWNED_CAMERAS),
    "planner.list_person_lenses": list(_OWNED_LENSES),
    "planner.list_person_mount_adapters": [],
    "planner.list_plan_gear": list(_PLAN_GEAR_ROWS),
    "planner.list_shot_locations": list(_SHOT_LOCATIONS),
    "planner.list_shot_setups": list(_SHOT_SETUPS),
    "planner.list_shots": list(_SHOTS),
    "planner.list_timeline_entries": [],
    "planner.list_plan_references": list(_PLAN_REFERENCES),
    "planner.list_plan_reference_folders": [],
}


def _build_plan_search_row(
    *,
    plan_number: int,
    plan_name: str,
    locality: str,
    shoot_date: date | None,
    plan_status: PlanStatus,
    approved_location_name: str | None,
    total_matching_count: int,
) -> PlanSearchRow:
    """Return one `planner.find_plans` row of a plan not past or archived.

    A plan at the `shoot_schedule` stage is still gathering its schedule, and
    every later stage has a confirmed one, as in the database.

    Args:
        plan_number: Makes the plan's id.
        plan_name: The plan's title.
        locality: The shoot city.
        shoot_date: The shoot day, or None for a plan with no date yet.
        plan_status: The plan's stage.
        approved_location_name: The approved location, or None while the
            plan has none.
        total_matching_count: How many rows the search returns in all.

    Returns:
        The search row.
    """
    shoot_schedule_status: ShootScheduleStatus = "confirmed"
    if plan_status == "shoot_schedule":
        shoot_schedule_status = "gathering_schedule"
    return PlanSearchRow(
        plan_id=UUID(int=60 + plan_number),
        plan_name=plan_name,
        plan_status=plan_status,
        shoot_schedule_status=shoot_schedule_status,
        subject=None,
        shoot_date=shoot_date,
        window_start_local=None,
        window_end_local=None,
        window_starts_next_day=False,
        locality=locality,
        country="United States",
        is_past=False,
        is_archived=False,
        has_approved_location=approved_location_name is not None,
        approved_location_name=approved_location_name,
        created_at=EVAL_ROWS_STORED_AT,
        total_matching_count=total_matching_count,
    )


# What `find_plans` returns by default: the person's four upcoming plans.
EVAL_UPCOMING_PLAN_ROWS = (
    _build_plan_search_row(
        plan_number=1,
        plan_name=EVAL_PLAN_NAME,
        locality="New York",
        shoot_date=date(2026, 12, 12),
        plan_status="approved",
        approved_location_name="Pier 1, Brooklyn Bridge Park",
        total_matching_count=4,
    ),
    _build_plan_search_row(
        plan_number=2,
        plan_name="Winter Fashion Lookbook",
        locality="New York",
        shoot_date=date(2026, 12, 20),
        plan_status="location_scouting",
        approved_location_name=None,
        total_matching_count=4,
    ),
    _build_plan_search_row(
        plan_number=3,
        plan_name="Rooftop Band Photos",
        locality="Jersey City",
        shoot_date=date(2027, 1, 9),
        plan_status="draft_submitted",
        approved_location_name=None,
        total_matching_count=4,
    ),
    _build_plan_search_row(
        plan_number=4,
        plan_name="Engagement Session",
        locality="Hoboken",
        shoot_date=date(2027, 2, 14),
        plan_status="location_scouting",
        approved_location_name=None,
        total_matching_count=4,
    ),
)

# What `find_plans` returns for a question about plans with no date yet.
EVAL_UNDATED_PLAN_ROWS = (
    _build_plan_search_row(
        plan_number=5,
        plan_name="Winter Fashion Lookbook",
        locality="New York",
        shoot_date=None,
        plan_status="shoot_schedule",
        approved_location_name=None,
        total_matching_count=2,
    ),
    _build_plan_search_row(
        plan_number=6,
        plan_name="Rooftop Band Photos",
        locality="Jersey City",
        shoot_date=None,
        plan_status="shoot_schedule",
        approved_location_name=None,
        total_matching_count=2,
    ),
)
