"""Seeds the busy photographer's plans, contacts and kits into the scratch database.

Run it from the project root, after the gear script has given the person their
gear:

    PYTHONPATH=. .venv/bin/python .claude/skills/qa-shared/scripts/seed_busy_photographer.py --person-id <uuid>

It loads real places and gear from the scratch database, asks
`busy_photographer_builder` to invent about 370 different plans, refuses to write
anything if two plans repeat each other, and then writes everything in one
transaction. It only ever connects to the scratch container (database `scratch`
on port 55432), so it cannot change the real database by mistake.
"""

import argparse
import os
import random
import statistics
import sys
import uuid
from collections import Counter
from datetime import datetime, time, timedelta, timezone

import psycopg
from psycopg.types.json import Jsonb

from busy_photographer_builder import (
    DEFAULT_FUTURE_DAYS,
    DEFAULT_PAST_DAYS,
    build_editor_state,
    build_plan_drafts,
    find_duplicate_plan_content,
)
from busy_photographer_contacts import build_participant_roster
from busy_photographer_records import (
    OwnedKit,
    ParticipantDraft,
    PlaceChoice,
    PlanDraft,
    SeedCatalog,
)

SCRATCH_DATABASE_NAME = "scratch"
SCRATCH_DATABASE_PORT = 55432
DEFAULT_RANDOM_SEED = 20261030
PARTICIPANT_COUNT = 160

# Which lenses fit which body. A lens fits when it has the body's mount, or when an
# owned adapter joins the lens's mount to the body's mount. The adapters are made
# by `seed_busy_photographer_gear.sql`.
KIT_LENS_NAMES_BY_CAMERA_NAME = {
    "Canon EOS R5": ("Canon RF 24-70mm F2.8L IS USM", "Canon RF 70-200mm F2.8L IS USM", "Canon EF 85mm f/1.2L II USM", "Canon EF 16-35mm f/2.8L III USM"),
    "Sony ILCE-7RM5": ("Sony FE 24-70mm f/2.8 GM II", "Sony FE 85mm f/1.4 GM", "KMZ MC Helios-44M-4 58mm 1:2", "Canon EF 85mm f/1.2L II USM"),
    "Fujifilm GFX100S II": ("Fujifilm GF110mmF2 R LM WR", "Fujifilm GF45mmF2.8 R WR"),
    "Sony ILCE-7M4": ("Sony FE 35mm f/1.4 GM (SEL35F14GM)", "Sony FE 24-70mm f/2.8 GM II", "Nikon AF-S Nikkor 70-200mm f/2.8E FL ED VR 164"),
}


def parse_arguments() -> argparse.Namespace:
    """Read the command line.

    Returns:
        The parsed arguments: `person_id`, `random_seed`, `past_days` and `future_days`.
    """
    parser = argparse.ArgumentParser(description="Seed the busy photographer's plans into the scratch database.")
    parser.add_argument("--person-id", dest="person_id", required=True, type=uuid.UUID, help="Id of the person made by POST /api/people.")
    parser.add_argument("--random-seed", dest="random_seed", type=int, default=DEFAULT_RANDOM_SEED, help="Same seed and person, same plans.")
    parser.add_argument("--past-days", dest="past_days", type=int, default=DEFAULT_PAST_DAYS, help="Days before today that may hold a shoot.")
    parser.add_argument("--future-days", dest="future_days", type=int, default=DEFAULT_FUTURE_DAYS, help="Days after today that may hold a shoot. 0 makes every plan a past plan.")
    return parser.parse_args()


def connect_to_scratch_database() -> psycopg.Connection:
    """Open a connection, and refuse to open one to anything but the scratch database.

    The seed deletes nothing but it does insert thousands of rows, and the real
    database holds real data. Checking the name and port here stops a stray
    `POSTGRES_*` setting from pointing the seed at it.

    Returns:
        An open connection with autocommit off.

    Raises:
        SystemExit: If the settings do not name the scratch container.
    """
    database_name = os.environ.get("POSTGRES_DB", SCRATCH_DATABASE_NAME)
    database_port = int(os.environ.get("POSTGRES_PORT", SCRATCH_DATABASE_PORT))
    if database_name != SCRATCH_DATABASE_NAME or database_port != SCRATCH_DATABASE_PORT:
        sys.exit(f"Refusing to seed {database_name} on port {database_port}: only the scratch database is allowed.")
    return psycopg.connect(
        host="localhost",
        port=database_port,
        dbname=database_name,
        user=os.environ.get("POSTGRES_USER", "scratch"),
        password=os.environ.get("POSTGRES_PASSWORD", "scratch"),
    )


def load_places(*, cursor: psycopg.Cursor) -> tuple[list[PlaceChoice], list[PlaceChoice]]:
    """Read the catalog's cities and spots.

    Approved plans need a spot (`planner.shoot_location.poi_id` cannot be empty),
    so they use the first list. A city with no spot can only host a plan that has
    not picked its location yet, so those cities are returned separately.

    Args:
        cursor: An open database cursor.

    Returns:
        The places that have a spot, and the cities that have none.
    """
    cursor.execute(
        """
        SELECT l.locality_id, l.locality, l.administrative_area_level_1, l.country, l.timezone_name,
               l.latitude, l.longitude, p.poi_id, p.poi_name
        FROM caches.poi p
        JOIN caches.locality l ON l.locality_id = p.locality_id
        WHERE l.timezone_name IS NOT NULL
        ORDER BY p.poi_id
        """
    )
    places_with_spot = [
        PlaceChoice(*row, place_display_name=row[8]) for row in cursor.fetchall()
    ]
    cursor.execute(
        """
        SELECT l.locality_id, l.locality, l.administrative_area_level_1, l.country, l.timezone_name,
               l.latitude, l.longitude
        FROM caches.locality l
        WHERE l.timezone_name IS NOT NULL
          AND NOT EXISTS (SELECT 1 FROM caches.poi p WHERE p.locality_id = l.locality_id)
        ORDER BY l.locality_id
        """
    )
    cities_without_spot = [
        PlaceChoice(*row, poi_id=None, poi_name=None, place_display_name=row[1]) for row in cursor.fetchall()
    ]
    return places_with_spot, cities_without_spot


def load_owned_kits(*, cursor: psycopg.Cursor, person_id: uuid.UUID) -> list[OwnedKit]:
    """Read the person's gear and group each body with the lenses that fit it.

    Args:
        cursor: An open database cursor.
        person_id: The photographer.

    Returns:
        One kit per owned body.

    Raises:
        SystemExit: If a body or lens the kit list names is not in the person's locker.
    """
    cursor.execute(
        """
        SELECT person_gear.item_id,
               COALESCE(camera.maker || ' ' || camera.model, lens.maker || ' ' || lens.model)
        FROM planner.person_gear AS person_gear
        LEFT JOIN gear.camera AS camera ON camera.item_id = person_gear.item_id
        LEFT JOIN gear.lens AS lens ON lens.item_id = person_gear.item_id
        WHERE person_gear.person_id = %(person_id)s AND person_gear.gear_type IN ('camera', 'lens')
        """,
        {"person_id": person_id},
    )
    item_id_by_name = {name: item_id for item_id, name in cursor.fetchall()}
    owned_kits = []
    for camera_name, lens_names in KIT_LENS_NAMES_BY_CAMERA_NAME.items():
        missing_names = [name for name in (camera_name, *lens_names) if name not in item_id_by_name]
        if missing_names:
            sys.exit(f"The person does not own: {missing_names}. Run seed_busy_photographer_gear.sql first.")
        lenses = tuple((item_id_by_name[lens_name], lens_name) for lens_name in lens_names)
        owned_kits.append(OwnedKit(camera=(item_id_by_name[camera_name], camera_name), lenses=lenses))
    return owned_kits


def refuse_if_person_already_has_plans(*, cursor: psycopg.Cursor, person_id: uuid.UUID) -> None:
    """Stop when the person already has plans, so a second run cannot double the data.

    Args:
        cursor: An open database cursor.
        person_id: The photographer.

    Raises:
        SystemExit: If the person owns any plan.
    """
    cursor.execute("SELECT count(*) FROM planner.plan WHERE person_id = %(person_id)s", {"person_id": person_id})
    existing_plan_count = cursor.fetchone()[0]
    if existing_plan_count > 0:
        sys.exit(f"This person already has {existing_plan_count} plans. Use a new person for a fresh seed.")


def write_participants(*, cursor: psycopg.Cursor, person_id: uuid.UUID, roster: list[ParticipantDraft]) -> None:
    """Insert the contact list and each contact's channels.

    Args:
        cursor: An open database cursor.
        person_id: The photographer who owns the contacts.
        roster: The contacts to write.
    """
    participant_rows = []
    channel_rows = []
    for contact in roster:
        notes_json = Jsonb(build_editor_state(paragraphs=[contact.notes_text])) if contact.notes_text else None
        participant_rows.append(
            (contact.participant_id, person_id, contact.first_name, contact.last_name, contact.display_name, notes_json, contact.notes_text, contact.is_archived)
        )
        for channel in contact.channels:
            channel_rows.append((contact.participant_id, channel.channel_type, channel.contact_address))
    cursor.executemany(
        """
        INSERT INTO planner.participant
            (participant_id, owner_person_id, first_name, last_name, display_name, notes_json, notes_text, is_archived)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        participant_rows,
    )
    cursor.executemany(
        "INSERT INTO planner.contact_channel (participant_id, channel_type, contact_address) VALUES (%s, %s, %s)",
        channel_rows,
    )


def minute_to_clock_time(*, minute_of_day: int | None) -> time | None:
    """Turn minutes after midnight into a clock time, keeping None as None.

    Args:
        minute_of_day: Minutes after local midnight, or None.
    """
    if minute_of_day is None:
        return None
    return time(hour=minute_of_day // 60, minute=minute_of_day % 60)


def write_plan_and_session(*, cursor: psycopg.Cursor, person_id: uuid.UUID, plan: PlanDraft) -> None:
    """Insert the plan row, its session, and the session messages for the plan's stage.

    Every plan has the photographer's request. A plan whose schedule was
    confirmed also has the assistant's confirmation message, in the same format
    the app writes.

    Args:
        cursor: An open database cursor.
        person_id: The photographer.
        plan: The plan to write.
    """
    description_json = Jsonb(build_editor_state(paragraphs=plan.description_paragraphs))
    cursor.execute(
        """
        INSERT INTO planner.plan
            (plan_id, person_id, created_at, user_request, plan_name, plan_status, failure_reason, is_archived,
             photo_display_mode, ripple_shots, description_json, description_text)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            plan.plan_id, person_id, plan.created_at, plan.user_request, plan.plan_name, plan.plan_status, plan.failure_reason,
            plan.is_archived, plan.photo_display_mode, plan.ripple_shots, description_json, "\n\n".join(plan.description_paragraphs),
        ),
    )
    cursor.execute(
        "INSERT INTO planner.session (session_id, person_id, plan_id, session_name, created_at) VALUES (%s, %s, %s, 'Shoot Schedule', %s)",
        (plan.session_id, person_id, plan.plan_id, plan.created_at),
    )
    message_rows = [(plan.session_id, "user", Jsonb(plan.user_request), "text", None, plan.created_at)]
    if plan.shoot_schedule_status == "confirmed":
        confirmation_payload = {
            "subject": plan.theme.subject,
            "locality": plan.place.locality,
            "country": plan.place.country,
            "shoot_date": str(plan.shoot_date),
            "time_of_day": plan.time_of_day,
            "administrative_area_level_1": plan.place.administrative_area_level_1,
            "window_start_local": str(minute_to_clock_time(minute_of_day=plan.window_start_minute)),
            "window_end_local": str(minute_to_clock_time(minute_of_day=plan.window_end_minute)),
        }
        confirmation_text = "Shoot schedule confirmed. " + "; ".join(f"{key}: {value}" for key, value in confirmation_payload.items() if value is not None)
        message_rows.append(
            (plan.session_id, "assistant", Jsonb(confirmation_text), "shoot_schedule_confirmed", Jsonb(confirmation_payload), plan.created_at + timedelta(minutes=5))
        )
    cursor.executemany(
        """
        INSERT INTO planner.message (session_id, message_role, content, is_visible_to_user, message_kind, message_payload, created_at)
        VALUES (%s, %s, %s, TRUE, %s, %s, %s)
        """,
        message_rows,
    )


def write_shoot_schedule_and_location(*, cursor: psycopg.Cursor, plan: PlanDraft) -> None:
    """Insert the shoot schedule, the chosen spot if there is one, and the link between them.

    Only an approved plan has a chosen spot (`shoot_location`). Other plans keep
    a link row with no location, which is what the app writes while it is still
    scouting.

    Args:
        cursor: An open database cursor.
        plan: The plan to write.
    """
    is_confirmed = plan.shoot_schedule_status == "confirmed"
    cursor.execute(
        """
        INSERT INTO planner.shoot_schedule
            (shoot_schedule_id, plan_id, shoot_schedule_status, subject, locality, administrative_area_level_1, country,
             shoot_date, window_start_local, window_end_local, time_of_day, locality_id, failure_reason, created_at, confirmed_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            plan.shoot_schedule_id, plan.plan_id, plan.shoot_schedule_status, plan.theme.subject, plan.place.locality,
            plan.place.administrative_area_level_1, plan.place.country, plan.shoot_date,
            minute_to_clock_time(minute_of_day=plan.window_start_minute), minute_to_clock_time(minute_of_day=plan.window_end_minute),
            plan.time_of_day, plan.place.locality_id, plan.failure_reason, plan.created_at,
            plan.created_at + timedelta(minutes=5) if is_confirmed else None,
        ),
    )
    shoot_location_id = None
    if plan.plan_status == "approved":
        shoot_location_id = uuid.uuid5(plan.plan_id, "shoot-location")
        cursor.execute(
            "INSERT INTO planner.shoot_location (shoot_location_id, plan_id, poi_id, label, created_at) VALUES (%s, %s, %s, %s, %s)",
            (shoot_location_id, plan.plan_id, plan.place.poi_id, plan.theme.subject.title(), plan.created_at + timedelta(minutes=20)),
        )
    cursor.execute(
        """
        INSERT INTO planner.shoot_schedule_location
            (plan_id, shoot_schedule_id, shoot_location_id, plan_association, approved_at, created_at)
        VALUES (%s, %s, %s, 'current', %s, %s)
        """,
        (
            plan.plan_id, plan.shoot_schedule_id, shoot_location_id,
            plan.created_at + timedelta(minutes=10) if shoot_location_id else None, plan.created_at,
        ),
    )


def write_shot_list(*, cursor: psycopg.Cursor, plan: PlanDraft) -> None:
    """Insert the plan's locations, setups and shots.

    Locations and setups are numbered across the whole plan. Shots are numbered
    inside their setup, which is how the app's own insert functions number them.

    Args:
        cursor: An open database cursor.
        plan: The plan to write.
    """
    location_ids = [uuid.uuid5(plan.plan_id, f"shot-location-{index}") for index in range(len(plan.shot_location_names))]
    cursor.executemany(
        "INSERT INTO planner.shot_location (shot_location_id, plan_id, sequence, location_name) VALUES (%s, %s, %s, %s)",
        [(location_id, plan.plan_id, index + 1, name) for index, (location_id, name) in enumerate(zip(location_ids, plan.shot_location_names))],
    )
    cursor.executemany(
        "INSERT INTO planner.shot_setup (shot_setup_id, plan_id, shot_location_id, sequence, setup_name) VALUES (%s, %s, %s, %s, %s)",
        [(setup.shot_setup_id, plan.plan_id, location_ids[setup.location_index], index + 1, setup.setup_name) for index, setup in enumerate(plan.setups)],
    )
    shot_rows = []
    for setup in plan.setups:
        for shot_index, shot in enumerate(setup.shots):
            shot_rows.append(
                (shot.shot_id, plan.plan_id, setup.shot_setup_id, shot_index + 1, shot.title, shot.description, shot.shot_type,
                 shot.pose, shot.lighting, shot.capture_status, shot.captured_at, shot.shot_status)
            )
    cursor.executemany(
        """
        INSERT INTO planner.shot
            (shot_id, plan_id, shot_setup_id, sequence, title, description, shot_type, pose, lighting, capture_status, captured_at, shot_status)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        shot_rows,
    )


def write_timeline(*, cursor: psycopg.Cursor, plan: PlanDraft) -> None:
    """Insert the Shoot Day chart blocks.

    Args:
        cursor: An open database cursor.
        plan: The plan to write.
    """
    cursor.executemany(
        """
        INSERT INTO planner.timeline_entry
            (plan_id, start_minute_of_shoot_day, end_minute_of_shoot_day, title, entry_kind,
             shot_id, shot_setup_id, is_locked, timeline_status)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        [
            (plan.plan_id, entry.start_minute_of_shoot_day, entry.end_minute_of_shoot_day,
             entry.title, entry.entry_kind, entry.shot_id, entry.shot_setup_id, entry.is_locked, entry.timeline_status)
            for entry in plan.timeline_entries
        ],
    )


def write_gear_notes_and_people(*, cursor: psycopg.Cursor, plan: PlanDraft, roster: list[ParticipantDraft]) -> None:
    """Insert the plan's kit, notes and contacts.

    Args:
        cursor: An open database cursor.
        plan: The plan to write.
        roster: Every contact, so a plan's roster index can be turned into an id.
    """
    cursor.executemany(
        """
        INSERT INTO planner.plan_gear (plan_id, item_id, gear_type, display_name, gear_source, plan_gear_status)
        VALUES (%s, %s, %s, %s, 'owned', 'accepted')
        """,
        [(plan.plan_id, item_id, gear_type, display_name) for item_id, gear_type, display_name in plan.gear],
    )
    cursor.executemany(
        "INSERT INTO planner.plan_note (plan_id, title, content_json, content_text, created_at, updated_at) VALUES (%s, %s, %s, %s, %s, %s)",
        [
            (plan.plan_id, note.title, Jsonb(build_editor_state(paragraphs=note.paragraphs)), "\n\n".join(note.paragraphs), note.created_at, note.created_at)
            for note in plan.notes
        ],
    )
    cursor.executemany(
        "INSERT INTO planner.plan_participant (plan_id, participant_id, plan_role) VALUES (%s, %s, %s)",
        [(plan.plan_id, roster[roster_index].participant_id, role) for roster_index, role in plan.participant_roles],
    )


def write_pictures(*, cursor: psycopg.Cursor, plan: PlanDraft) -> None:
    """Insert the plan's mood board, shot reference pictures and custom hero photo.

    The board's folders are numbered from 1 and each picture is numbered from 1 inside
    its folder (or among the unfiled pictures), which is how the app's insert function
    numbers them. A shot with a reference picture also gets its
    `reference_image_updated_at` set, because the app shows a shot's picture only when
    that column says it has one.

    Args:
        cursor: An open database cursor.
        plan: The plan to write.
    """
    cursor.executemany(
        "INSERT INTO planner.plan_reference_folder (plan_reference_folder_id, plan_id, folder_name, sort_position) VALUES (%s, %s, %s, %s)",
        [(folder.plan_reference_folder_id, plan.plan_id, folder.folder_name, index + 1) for index, folder in enumerate(plan.reference_folders)],
    )
    next_position_by_folder_index: Counter = Counter()
    reference_rows = []
    image_rows = []
    for reference in plan.references:
        next_position_by_folder_index[reference.folder_index] += 1
        folder_id = None if reference.folder_index is None else plan.reference_folders[reference.folder_index].plan_reference_folder_id
        reference_rows.append(
            (reference.plan_reference_id, plan.plan_id, folder_id, reference.caption, reference.tags,
             reference.image_width_px, reference.image_height_px, next_position_by_folder_index[reference.folder_index])
        )
        image_rows.append((reference.plan_reference_id, reference.image_bytes))
    cursor.executemany(
        """
        INSERT INTO planner.plan_reference
            (plan_reference_id, plan_id, plan_reference_folder_id, caption, tags, image_width_px, image_height_px, sort_position)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        reference_rows,
    )
    cursor.executemany("INSERT INTO planner.plan_reference_image (plan_reference_id, image_bytes) VALUES (%s, %s)", image_rows)

    for shot_id, image_bytes in plan.shot_reference_images.items():
        cursor.execute("INSERT INTO planner.shot_reference_image (shot_id, image_bytes) VALUES (%s, %s)", (shot_id, image_bytes))
        cursor.execute("UPDATE planner.shot SET reference_image_updated_at = now() WHERE shot_id = %s", (shot_id,))
    if plan.custom_image_bytes is not None:
        cursor.execute("INSERT INTO planner.plan_custom_image (plan_id, image_bytes) VALUES (%s, %s)", (plan.plan_id, plan.custom_image_bytes))


def write_plan(*, cursor: psycopg.Cursor, person_id: uuid.UUID, plan: PlanDraft, roster: list[ParticipantDraft]) -> None:
    """Write every table row that belongs to one plan.

    Args:
        cursor: An open database cursor.
        person_id: The photographer.
        plan: The plan to write.
        roster: Every contact.
    """
    write_plan_and_session(cursor=cursor, person_id=person_id, plan=plan)
    write_shoot_schedule_and_location(cursor=cursor, plan=plan)
    if plan.setups:
        write_shot_list(cursor=cursor, plan=plan)
    if plan.timeline_entries:
        write_timeline(cursor=cursor, plan=plan)
    write_gear_notes_and_people(cursor=cursor, plan=plan, roster=roster)
    write_pictures(cursor=cursor, plan=plan)


def print_report(*, plans: list[PlanDraft], roster: list[ParticipantDraft], today_text: str) -> None:
    """Print what was seeded, so the person running the test can compare it with the app.

    Args:
        plans: The plans written.
        roster: The contacts written.
        today_text: Today's date, for the past and future counts.
    """
    shot_counts = [sum(len(setup.shots) for setup in plan.setups) for plan in plans if plan.setups] or [0]
    status_counts = Counter(("archived " if plan.is_archived else "") + plan.plan_status for plan in plans)
    dated_plans = [plan for plan in plans if plan.shoot_date is not None]
    past_count = sum(1 for plan in dated_plans if str(plan.shoot_date) < today_text)
    plans_per_day = Counter(plan.shoot_date for plan in dated_plans)
    print(f"plans: {len(plans)} ({past_count} past, {len(dated_plans) - past_count} today or later), contacts: {len(roster)}")
    print(f"plan states: {dict(status_counts)}")
    print(f"days with two plans: {sum(1 for count in plans_per_day.values() if count > 1)}")
    print(f"shots per plan: min {min(shot_counts)}, median {statistics.median(shot_counts)}, max {max(shot_counts)}; total {sum(shot_counts)}")
    print(f"setups per plan: min {min((len(p.setups) for p in plans if p.setups), default=0)}, max {max(len(p.setups) for p in plans)}")
    print(f"distinct places: {len({plan.place.locality_id + str(plan.place.poi_id) for plan in plans})}")
    print(f"distinct shot titles: {len({shot.title for plan in plans for setup in plan.setups for shot in setup.shots})}")
    boards = [plan for plan in plans if plan.references]
    picture_bytes = sum(len(reference.image_bytes) for plan in boards for reference in plan.references)
    print(
        f"mood boards: {len(boards)} plans, {sum(len(plan.references) for plan in boards)} pictures "
        f"({picture_bytes / 1_000_000:.0f} MB), largest board {max((len(plan.references) for plan in boards), default=0)}, "
        f"{sum(len(plan.reference_folders) for plan in boards)} folders; "
        f"shot reference pictures: {sum(len(plan.shot_reference_images) for plan in plans)}; "
        f"custom hero photos: {sum(1 for plan in plans if plan.custom_image_bytes is not None)}"
    )


def main() -> None:
    """Build the plans, check they are all different, and write them in one transaction."""
    arguments = parse_arguments()
    # The person id is part of the seed because ids come from the generator: two people seeded with the same
    # number would otherwise get the same primary keys and collide in one database.
    rng = random.Random(f"{arguments.random_seed}-{arguments.person_id}")
    today = datetime.now(tz=timezone.utc).date()

    with connect_to_scratch_database() as connection, connection.cursor() as cursor:
        refuse_if_person_already_has_plans(cursor=cursor, person_id=arguments.person_id)
        places_with_spot, cities_without_spot = load_places(cursor=cursor)
        owned_kits = load_owned_kits(cursor=cursor, person_id=arguments.person_id)

        roster = build_participant_roster(rng=rng, participant_count=PARTICIPANT_COUNT)
        catalog = SeedCatalog(
            places_with_spot=places_with_spot, cities_without_spot=cities_without_spot, roster=roster, owned_kits=owned_kits
        )
        plans = build_plan_drafts(
            rng=rng, today=today, past_days=arguments.past_days, future_days=arguments.future_days, catalog=catalog
        )
        duplicate_problems = find_duplicate_plan_content(plans=plans)
        if duplicate_problems:
            sys.exit("Plans are not all different: " + ", ".join(duplicate_problems))

        write_participants(cursor=cursor, person_id=arguments.person_id, roster=roster)
        for plan in plans:
            write_plan(cursor=cursor, person_id=arguments.person_id, plan=plan, roster=roster)
    print_report(plans=plans, roster=roster, today_text=str(today))


if __name__ == "__main__":
    main()
