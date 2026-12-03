"""Invents the busy photographer's plans in memory, one unique plan at a time.

`seed_busy_photographer.py` loads real places and gear from the scratch database,
calls `build_plan_drafts` here, and writes the result. Nothing in this module
touches the database, so the same seed number always gives the same plans.

Why not clone the 30 sample plans: a clone has the same shots, setups and timeline
shape every time, so a tester measures one plan 340 times. Here every plan gets its
own client, place, window, brief, number of locations, setups and shots, its own
timeline shape, and a mix of states (approved, archived, failed, half-finished,
past with captured shots, future, two shoots on one day).

Run it with the project root on `PYTHONPATH`: `busy_photographer_windows` imports
the project's own sun-event code.
"""

import random
from collections.abc import Callable
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from busy_photographer_contacts import pick_participants_for_plan
from busy_photographer_pictures import add_pictures
from busy_photographer_records import (
    NoteDraft,
    OwnedKit,
    PlanDraft,
    SeedCatalog,
    ShootChoices,
    ShootDaySlot,
    UsedTexts,
    make_id,
)
from busy_photographer_shots import build_setups_and_locations, decide_shot_count
from busy_photographer_timeline import build_timeline_entries
from busy_photographer_vocabulary import (
    NAME_QUALIFIERS,
    SHARED_CLIENT_REQUEST_SENTENCES,
    SHARED_FAILURE_REASONS,
    SHARED_LOGISTICS_SENTENCES,
    SHARED_MOODS,
    SHARED_NOTE_TITLES,
    SHARED_POST_SHOOT_SENTENCES,
    SHOOT_THEMES,
)
from busy_photographer_windows import choose_shoot_window

# Default spans of days the plans cover: some already past (so captured shots and
# post-shoot notes exist), the rest up to 14 months ahead. A smaller span makes a
# smaller profile; a span with no future makes a returning user whose plans are all past.
DEFAULT_PAST_DAYS = 75
DEFAULT_FUTURE_DAYS = 428

# How likely each weekday is to hold a shoot. A busy photographer works most
# weekdays, many Saturdays and few Sundays. Monday is 0.
SHOOT_CHANCE_BY_WEEKDAY = {0: 0.88, 1: 0.9, 2: 0.88, 3: 0.9, 4: 0.85, 5: 0.5, 6: 0.1}

DOUBLE_BOOKED_DAY_COUNT = 14
OVERLAPPING_DAY_COUNT = 4


def build_editor_state(*, paragraphs: list[str]) -> dict:
    """Wrap plain paragraphs in the rich-text JSON the plan editor stores.

    The plan description and the notes are saved as editor state (a JSON tree
    with a `root`), and the backend refuses a value without one. A list of
    paragraphs becomes that tree with one text node per paragraph.

    Args:
        paragraphs: The text, one string per paragraph.

    Returns:
        The editor state dictionary.
    """
    paragraph_nodes = []
    for paragraph_text in paragraphs:
        text_node = {"detail": 0, "format": 0, "mode": "normal", "style": "", "text": paragraph_text, "type": "text", "version": 1}
        paragraph_nodes.append(
            {"children": [text_node], "direction": "ltr", "format": "", "indent": 0, "type": "paragraph", "version": 1, "textFormat": 0, "textStyle": ""}
        )
    return {"root": {"children": paragraph_nodes, "direction": "ltr", "format": "", "indent": 0, "type": "root", "version": 1}}


def list_shoot_day_slots(*, rng: random.Random, today: date, past_days: int, future_days: int) -> list[ShootDaySlot]:
    """Pick the days the photographer shoots, with a few days that hold two shoots.

    Most weekdays and many Saturdays are booked. Some days get a second shoot
    that fits around the first, and a few get one that overlaps it, so the
    "same day" warning and the overlap case both have data. A short span has
    fewer such days: at most a third of the shoot days hold two shoots.

    Args:
        rng: The seeded random generator.
        today: The date the seed runs on.
        past_days: How many days before today may hold a shoot.
        future_days: How many days after today may hold a shoot.

    Returns:
        One slot per plan, in date order.
    """
    shoot_days = []
    for day_offset in range(-past_days, future_days + 1):
        candidate_day = today + timedelta(days=day_offset)
        is_today = day_offset == 0
        if not is_today and rng.random() < SHOOT_CHANCE_BY_WEEKDAY[candidate_day.weekday()]:
            shoot_days.append(candidate_day)

    two_shoot_day_count = min(DOUBLE_BOOKED_DAY_COUNT + OVERLAPPING_DAY_COUNT, len(shoot_days) // 3)
    double_booked_count = two_shoot_day_count * DOUBLE_BOOKED_DAY_COUNT // (DOUBLE_BOOKED_DAY_COUNT + OVERLAPPING_DAY_COUNT)
    two_shoot_days = rng.sample(population=shoot_days, k=two_shoot_day_count)
    double_booked_days = two_shoot_days[:double_booked_count]
    overlapping_days = two_shoot_days[double_booked_count:]

    slots = []
    for shoot_day in shoot_days:
        if shoot_day in double_booked_days:
            slots.append(ShootDaySlot(shoot_date=shoot_day, window_kind="morning_only"))
            slots.append(ShootDaySlot(shoot_date=shoot_day, window_kind="evening_only"))
        elif shoot_day in overlapping_days:
            slots.append(ShootDaySlot(shoot_date=shoot_day, window_kind="morning_only"))
            slots.append(ShootDaySlot(shoot_date=shoot_day, window_kind="overlap_morning"))
        else:
            slots.append(ShootDaySlot(shoot_date=shoot_day, window_kind="any"))
    return slots


def pick_plan_status(*, rng: random.Random, is_past: bool) -> str:
    """Choose how far along a plan is.

    Most plans are approved. A past plan can only be approved or failed, because a
    half-finished plan for a day that already happened would only be confusing.
    Future plans can also still be scouting for a location or still collecting
    the date and time from the session.

    Args:
        rng: The seeded random generator.
        is_past: True when the shoot day is before today.

    Returns:
        approved, location_scouting, shoot_schedule or failed.
    """
    roll = rng.random()
    if roll < 0.03:
        return "failed"
    if is_past:
        return "approved"
    if roll < 0.07:
        return "location_scouting"
    if roll < 0.10:
        return "shoot_schedule"
    return "approved"


def pick_unused_text(*, rng: random.Random, make_candidate: Callable[[], str], used_texts: set[str], shoot_date: date) -> str:
    """Return a text nobody else in the seed has used yet.

    The function tries the generator a few times. If every try repeats an
    earlier text, it adds a qualifier such as "revisit", and as a last resort the
    month and year, so two plans can never end up with the same title.

    Args:
        rng: The seeded random generator.
        make_candidate: A function with no arguments that returns one candidate text.
        used_texts: Every text already used. The chosen text is added to it.
        shoot_date: The plan's day, used only in the last-resort suffix.

    Returns:
        A text that is not in `used_texts`.
    """
    for _ in range(25):
        candidate_text = make_candidate()
        if candidate_text not in used_texts:
            used_texts.add(candidate_text)
            return candidate_text
    base_text = make_candidate()
    qualified_text = f"{base_text} ({rng.choice(seq=NAME_QUALIFIERS)})"
    if qualified_text in used_texts:
        qualified_text = f"{base_text} ({shoot_date:%b %Y})"
    used_texts.add(qualified_text)
    return qualified_text


def pick_kit_gear(*, rng: random.Random, owned_kits: list[OwnedKit]) -> list[tuple]:
    """Choose the body and lenses a plan takes: one body, and some of the lenses that fit it.

    Only lenses that fit the chosen body (natively or through an owned adapter)
    are offered, so the Kit tab never shows a lens that cannot be mounted.

    Args:
        rng: The seeded random generator.
        owned_kits: The photographer's bodies, each with its fitting lenses.

    Returns:
        (item_id, gear_type, display_name) for the body and each lens.
    """
    kit = rng.choice(seq=owned_kits)
    lens_count = rng.randint(a=1, b=len(kit.lenses))
    chosen_lenses = rng.sample(population=kit.lenses, k=lens_count)
    gear = [(kit.camera[0], "camera", kit.camera[1])]
    gear.extend((lens_id, "lens", lens_name) for lens_id, lens_name in chosen_lenses)
    return gear


def mark_captured_shots(*, rng: random.Random, plan: PlanDraft) -> None:
    """Record what happened to each shot of a plan whose shoot day is already past.

    A day that has passed has results: most shots were taken, a few skipped, and
    a few the photographer never recorded. A shot that was shot must have been
    accepted first, so suggested shots in a past plan become accepted. The capture
    time is the shot's block start in the city's local time, or the window start if
    the shot was never scheduled. Removed shots stay planned.

    Args:
        rng: The seeded random generator.
        plan: The plan to change in place.
    """
    block_start_by_shot_id = {
        entry.shot_id: entry.start_minute_of_shoot_day for entry in plan.timeline_entries if entry.shot_id is not None
    }
    midnight_local = datetime.combine(plan.shoot_date, time(hour=0, minute=0), tzinfo=ZoneInfo(plan.place.timezone_name))
    for setup in plan.setups:
        for shot in setup.shots:
            if shot.shot_status == "removed":
                continue
            shot.shot_status = "accepted"
            shot.capture_status = rng.choices(population=["captured", "skipped", "planned"], weights=[85, 7, 8], k=1)[0]
            if shot.capture_status == "captured":
                start_minute = block_start_by_shot_id.get(shot.shot_id, plan.window_start_minute)
                shot.captured_at = midnight_local + timedelta(minutes=start_minute)
    for entry in plan.timeline_entries:
        entry.timeline_status = "accepted"


def build_plan_notes(*, rng: random.Random, plan: PlanDraft, is_past: bool) -> list[NoteDraft]:
    """Write the notes a plan has at its stage.

    A past plan usually has post-shoot notes that state how many shots were
    captured. A future plan has none to three prep notes about access, the
    client and the backup plan.

    Args:
        rng: The seeded random generator.
        plan: The plan the notes belong to.
        is_past: True when the shoot day is before today.

    Returns:
        The notes, possibly none.
    """
    latest_possible_time = datetime.now(tz=timezone.utc) - timedelta(minutes=30)
    if is_past:
        if rng.random() > 0.85:
            return []
        live_shots = [shot for setup in plan.setups for shot in setup.shots if shot.shot_status != "removed"]
        captured_count = sum(1 for shot in live_shots if shot.capture_status == "captured")
        paragraphs = [f"Captured {captured_count} of {len(live_shots)} planned shots.", *rng.sample(population=SHARED_POST_SHOOT_SENTENCES, k=2)]
        day_after_shoot = datetime.combine(plan.shoot_date + timedelta(days=1), time(hour=9, minute=0), tzinfo=timezone.utc)
        return [NoteDraft(title="Post-shoot notes", paragraphs=paragraphs, created_at=min(day_after_shoot, latest_possible_time))]

    note_titles = rng.sample(population=SHARED_NOTE_TITLES, k=rng.choice(seq=(0, 0, 1, 1, 2, 3)))
    notes = []
    for note_title in note_titles:
        logistics_sentence = rng.choice(seq=SHARED_LOGISTICS_SENTENCES).format(place=plan.place.place_display_name)
        paragraphs = [logistics_sentence, rng.choice(seq=SHARED_CLIENT_REQUEST_SENTENCES)]
        notes.append(NoteDraft(title=note_title, paragraphs=paragraphs, created_at=plan.created_at + timedelta(days=1)))
    return notes


def choose_shoot(*, rng: random.Random, slot: ShootDaySlot, today: date, catalog: SeedCatalog) -> ShootChoices:
    """Make the decisions that shape a plan before any text is written.

    The theme, the stage, the place, the people and the booked window are chosen
    together because the text and the shot list depend on all of them. Only an
    approved plan has a catalog spot; a plan that has not picked its location yet
    can be in any city.

    Args:
        rng: The seeded random generator.
        slot: The day and the kind of window.
        today: The date the seed runs on.
        catalog: Places, contacts and kits.

    Returns:
        The decisions.
    """
    theme = rng.choice(seq=SHOOT_THEMES)
    plan_status = pick_plan_status(rng=rng, is_past=slot.shoot_date < today)
    candidate_places = catalog.places_with_spot
    if plan_status != "approved":
        candidate_places = candidate_places + catalog.cities_without_spot
    place = rng.choice(seq=candidate_places)
    participant_roles, client_name = pick_participants_for_plan(rng=rng, theme=theme, roster=catalog.roster)
    window = choose_shoot_window(rng=rng, window_kind=slot.window_kind, theme=theme, shoot_date=slot.shoot_date, place=place)
    return ShootChoices(
        theme=theme,
        plan_status=plan_status,
        place=place,
        mood=rng.choice(seq=SHARED_MOODS),
        client_name=client_name,
        participant_roles=participant_roles,
        window=window,
    )


def build_plan_shell(*, rng: random.Random, slot: ShootDaySlot, today: date, choices: ShootChoices, used_texts: UsedTexts) -> PlanDraft:
    """Write the plan's name, request, description and dates, with no shots yet.

    The name and the request are checked against every earlier plan so none
    repeats. The description joins a goal sentence, two logistics sentences and,
    for a client shoot, one client request.

    Args:
        rng: The seeded random generator.
        slot: The day and the kind of window.
        today: The date the seed runs on. A past shoot was planned further ahead.
        choices: The decisions already made for this plan.
        used_texts: Names and requests used by earlier plans.

    Returns:
        A confirmed-schedule plan draft that has text and dates but no shot list.
    """
    theme = choices.theme
    place_name = choices.place.place_display_name
    plan_name = pick_unused_text(
        rng=rng,
        make_candidate=lambda: rng.choice(seq=theme.plan_name_templates).format(client=choices.client_name, place=place_name),
        used_texts=used_texts.plan_names,
        shoot_date=slot.shoot_date,
    )
    user_request = pick_unused_text(
        rng=rng,
        make_candidate=lambda: rng.choice(seq=theme.request_templates).format(client=choices.client_name or "me", place=place_name, mood=choices.mood),
        used_texts=used_texts.user_requests,
        shoot_date=slot.shoot_date,
    )
    description_paragraphs = [
        rng.choice(seq=theme.goal_sentences).format(client=choices.client_name or "The photographer", place=place_name, mood=choices.mood),
        " ".join(rng.sample(population=SHARED_LOGISTICS_SENTENCES, k=2)).format(place=place_name),
    ]
    if theme.has_client:
        description_paragraphs.append(rng.choice(seq=SHARED_CLIENT_REQUEST_SENTENCES))

    created_time = time(hour=rng.randint(a=7, b=21), minute=rng.randint(a=0, b=59))
    lead_days = rng.randint(a=5, b=60) if slot.shoot_date < today else rng.randint(a=1, b=40)
    created_at = datetime.combine(slot.shoot_date - timedelta(days=lead_days), created_time, tzinfo=timezone.utc)
    return PlanDraft(
        plan_id=make_id(rng=rng),
        session_id=make_id(rng=rng),
        shoot_schedule_id=make_id(rng=rng),
        theme=theme,
        place=choices.place,
        plan_status=choices.plan_status,
        shoot_schedule_status="confirmed",
        is_archived=False,
        failure_reason=None,
        plan_name=plan_name,
        user_request=user_request,
        description_paragraphs=description_paragraphs,
        created_at=min(created_at, datetime.now(tz=timezone.utc) - timedelta(minutes=30)),
        shoot_date=slot.shoot_date,
        window_start_minute=choices.window.start_minute,
        window_end_minute=choices.window.end_minute,
        time_of_day=choices.window.time_of_day,
        participant_roles=choices.participant_roles,
    )


def mark_plan_as_failed(*, rng: random.Random, plan: PlanDraft) -> None:
    """Turn a plan into one the assistant gave up on.

    A failed plan keeps its request and a reason, and has no people or shots,
    which is what the app stores when the session ends without a confirmed schedule.

    Args:
        rng: The seeded random generator.
        plan: The plan to change in place.
    """
    plan.shoot_schedule_status = "failed"
    plan.failure_reason = rng.choice(seq=SHARED_FAILURE_REASONS)
    plan.participant_roles = []


def mark_plan_as_still_collecting_schedule(*, plan: PlanDraft) -> None:
    """Turn a plan into one still asking the person for the date and time.

    The plan has no date or window yet and no people, so it appears in the list
    as an unscheduled plan.

    Args:
        plan: The plan to change in place.
    """
    plan.shoot_schedule_status = "gathering_schedule"
    plan.shoot_date = None
    plan.window_start_minute = None
    plan.window_end_minute = None
    plan.time_of_day = None
    plan.participant_roles = []


def add_shot_list(*, rng: random.Random, plan: PlanDraft, choices: ShootChoices) -> None:
    """Give the plan its locations, setups, shots, hero photo mode and ripple setting.

    The number of shots comes from how long the window is, so a short window
    gets few shots and a full production day gets many.

    Args:
        rng: The seeded random generator.
        plan: The plan to change in place.
        choices: The decisions already made for this plan.
    """
    window_minutes = choices.window.end_minute - choices.window.start_minute
    shot_count = decide_shot_count(rng=rng, window_minutes=window_minutes)
    plan.shot_location_names, plan.setups = build_setups_and_locations(
        rng=rng, theme=choices.theme, place=choices.place, shot_count=shot_count, mood=choices.mood
    )
    plan.photo_display_mode = rng.choices(population=["city", "location", "default"], weights=[35, 45, 20], k=1)[0]
    plan.ripple_shots = rng.random() < 0.25


def add_timeline_kit_and_notes(*, rng: random.Random, plan: PlanDraft, choices: ShootChoices, catalog: SeedCatalog, is_past: bool) -> None:
    """Give an approved plan its Shoot Day chart, kit, notes and, for a past day, its results.

    Args:
        rng: The seeded random generator.
        plan: The plan to change in place.
        choices: The decisions already made for this plan.
        catalog: Places, contacts and kits.
        is_past: True when the shoot day is before today.
    """
    plan.timeline_entries = build_timeline_entries(rng=rng, theme=choices.theme, window=choices.window, setups=plan.setups)
    plan.gear = pick_kit_gear(rng=rng, owned_kits=catalog.owned_kits)
    if is_past:
        mark_captured_shots(rng=rng, plan=plan)
        plan.is_archived = rng.random() < 0.10
    plan.notes = build_plan_notes(rng=rng, plan=plan, is_past=is_past)


def build_plan_draft(*, rng: random.Random, slot: ShootDaySlot, today: date, catalog: SeedCatalog, used_texts: UsedTexts) -> PlanDraft:
    """Invent one complete plan for one shoot day.

    Every plan gets text and dates. A failed plan and a plan still collecting its
    date stop there, because those stages have nothing more in the real app. A plan
    scouting for a location also has a shot list. An approved plan also has the
    chart, kit, notes and pictures, and a past one has its capture results.

    Args:
        rng: The seeded random generator.
        slot: The day and the kind of window.
        today: The date the seed runs on.
        catalog: Places, contacts and kits.
        used_texts: Names and requests used by earlier plans. This plan's are added.

    Returns:
        The plan draft.
    """
    choices = choose_shoot(rng=rng, slot=slot, today=today, catalog=catalog)
    plan = build_plan_shell(rng=rng, slot=slot, today=today, choices=choices, used_texts=used_texts)
    if choices.plan_status == "failed":
        mark_plan_as_failed(rng=rng, plan=plan)
        return plan
    if choices.plan_status == "shoot_schedule":
        mark_plan_as_still_collecting_schedule(plan=plan)
        return plan

    add_shot_list(rng=rng, plan=plan, choices=choices)
    if choices.plan_status == "approved":
        add_timeline_kit_and_notes(rng=rng, plan=plan, choices=choices, catalog=catalog, is_past=slot.shoot_date < today)
        add_pictures(rng=rng, plan=plan)
    return plan


def build_plan_drafts(*, rng: random.Random, today: date, past_days: int, future_days: int, catalog: SeedCatalog) -> list[PlanDraft]:
    """Build every plan for the busy photographer.

    One plan is built for each shoot day slot. Plan names and requests are
    tracked across all plans so none repeats.

    Args:
        rng: The seeded random generator.
        today: The date the seed runs on.
        past_days: How many days before today may hold a shoot.
        future_days: How many days after today may hold a shoot.
        catalog: Places, contacts and kits.

    Returns:
        The plans in shoot-date order.
    """
    used_texts = UsedTexts()
    return [
        build_plan_draft(rng=rng, slot=slot, today=today, catalog=catalog, used_texts=used_texts)
        for slot in list_shoot_day_slots(rng=rng, today=today, past_days=past_days, future_days=future_days)
    ]


def find_duplicate_plan_content(*, plans: list[PlanDraft]) -> list[str]:
    """List every way two plans repeat each other, so the seed can refuse to run.

    The point of the seed is that no plan is a copy of another. This checks the
    plan name, the request, the description, and the full ordered list of shot
    titles. An empty list means every plan is different.

    Args:
        plans: All plan drafts.

    Returns:
        One sentence per kind of duplicate found, empty when there is none.
    """
    plans_with_shots = [plan for plan in plans if plan.setups]
    values_by_label = {
        "plan names": [plan.plan_name for plan in plans],
        "requests": [plan.user_request for plan in plans],
        "descriptions": [" ".join(plan.description_paragraphs) for plan in plans],
        "shot lists": [tuple(shot.title for setup in plan.setups for shot in setup.shots) for plan in plans_with_shots],
    }
    problems = []
    for label, values in values_by_label.items():
        duplicate_count = len(values) - len(set(values))
        if duplicate_count > 0:
            problems.append(f"{duplicate_count} repeated {label}")
    return problems
