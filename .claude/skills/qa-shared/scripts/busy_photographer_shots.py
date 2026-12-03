"""Invents a plan's locations, setups and shots.

The number of shots follows how long the booked window is. They are then split into setups
(groups of shots from one camera position), and the setups are placed in one to four
locations inside the venue.
"""

import random

from busy_photographer_records import PlaceChoice, SetupDraft, ShotDraft, make_id
from busy_photographer_vocabulary import SHARED_LIGHTINGS, SHARED_SHOT_TIPS, ShootTheme

MAX_SHOTS_PER_PLAN = 72

SHOT_DURATION_MINUTES_CHOICES = (3, 4, 5, 5, 5, 5, 5, 5, 6, 6, 8, 8, 10, 10, 15)


def decide_shot_count(*, rng: random.Random, window_minutes: int) -> int:
    """Decide how many shots a window can hold, with room for plans that run long or short.

    A shot block averages about 6 minutes, and setups, moves and breaks add about
    a third on top. The count is scaled by a random factor so some plans are
    packed and some are loose. Very short windows get a handful of shots, and
    the biggest production days get up to `MAX_SHOTS_PER_PLAN`.

    Args:
        rng: The seeded random generator.
        window_minutes: Length of the shoot window.
    """
    if window_minutes <= 60:
        return rng.randint(a=3, b=6)
    shots_that_fit = window_minutes / 9
    shot_count = round(shots_that_fit * rng.uniform(a=0.55, b=1.1))
    return max(4, min(shot_count, MAX_SHOTS_PER_PLAN))


def split_into_groups(*, rng: random.Random, item_count: int, group_count: int) -> list[int]:
    """Split a number of items into groups of random, uneven sizes, each at least 1.

    Args:
        rng: The seeded random generator.
        item_count: How many items to divide.
        group_count: How many groups to make. Must not exceed `item_count`.

    Returns:
        The size of each group. The sizes add up to `item_count`.
    """
    cut_points = sorted(rng.sample(population=range(1, item_count), k=group_count - 1))
    boundaries = [0, *cut_points, item_count]
    return [boundaries[i + 1] - boundaries[i] for i in range(group_count)]


def build_shots_for_setup(
    *, rng: random.Random, theme: ShootTheme, shot_count: int, used_shot_titles: set[str], mood: str
) -> list[ShotDraft]:
    """Invent the shots of one setup.

    A title joins a framing, a subject and a place in the venue, such as "Wide
    frame: the couple walking on the old stone steps". Titles are unique inside
    the plan. Most shots carry a pose and a lighting note, and a few have none,
    because real plans are not perfectly filled in.

    Args:
        rng: The seeded random generator.
        theme: The kind of shoot.
        shot_count: How many shots to make.
        used_shot_titles: Titles already used in this plan. New titles are added.
        mood: The plan's mood word, kept so descriptions agree with the brief.

    Returns:
        The shots, in order.
    """
    shots = []
    for _ in range(shot_count):
        framing = rng.choice(seq=theme.framings)
        title = f"{framing.title_stem}: {rng.choice(seq=theme.shot_subjects)} {rng.choice(seq=theme.shot_settings)}"
        unique_title = title
        repeat_number = 2
        while unique_title in used_shot_titles:
            unique_title = f"{title} ({repeat_number})"
            repeat_number += 1
        used_shot_titles.add(unique_title)

        shots.append(
            ShotDraft(
                shot_id=make_id(rng=rng),
                title=unique_title,
                description=f"{framing.advice} {rng.choice(seq=SHARED_SHOT_TIPS)} Mood: {mood}.",
                shot_type=framing.shot_type if rng.random() < 0.95 else None,
                pose=rng.choice(seq=theme.poses) if rng.random() < 0.9 else None,
                lighting=rng.choice(seq=SHARED_LIGHTINGS) if rng.random() < 0.85 else None,
                shot_status=rng.choices(population=["accepted", "suggested", "removed"], weights=[82, 15, 3], k=1)[0],
                capture_status="planned",
                captured_at=None,
                duration_minutes=rng.choice(seq=SHOT_DURATION_MINUTES_CHOICES),
            )
        )
    return shots


def build_setups_and_locations(
    *, rng: random.Random, theme: ShootTheme, place: PlaceChoice, shot_count: int, mood: str
) -> tuple[list[str], list[SetupDraft]]:
    """Invent the venue's locations and the setups that sit inside them.

    The number of setups and locations follows the shot count, so a 4-shot quick
    shoot has one setup and a 70-shot production day has several setups across up
    to four places. About one plan in twenty ends with an empty setup the
    photographer has not filled yet.

    Args:
        rng: The seeded random generator.
        theme: The kind of shoot.
        place: The venue.
        shot_count: Total shots in the plan.
        mood: The plan's mood word.

    Returns:
        The location names, and the setups in order. Each setup's
        `location_index` points into the location names.
    """
    setup_count = max(1, min(9, round(shot_count / rng.uniform(a=3, b=8))))
    setup_count = min(setup_count, shot_count)
    location_count = 1 if shot_count < 10 else rng.choice(seq=(1, 1, 2, 2, 3, 4))
    location_count = min(location_count, setup_count)

    location_labels = rng.sample(population=theme.location_names, k=location_count)
    location_names = [f"{label}, {place.place_display_name}" for label in location_labels]

    setup_names = rng.sample(population=theme.setup_names, k=min(setup_count, len(theme.setup_names)))
    while len(setup_names) < setup_count:
        setup_names.append(f"{rng.choice(seq=theme.setup_names)} again")

    shots_per_setup = split_into_groups(rng=rng, item_count=shot_count, group_count=setup_count)
    used_shot_titles: set[str] = set()
    setups = []
    for setup_index, setup_name in enumerate(setup_names):
        shots = build_shots_for_setup(
            rng=rng, theme=theme, shot_count=shots_per_setup[setup_index], used_shot_titles=used_shot_titles, mood=mood
        )
        setups.append(
            SetupDraft(
                shot_setup_id=make_id(rng=rng),
                setup_name=setup_name,
                location_index=setup_index * location_count // setup_count,
                shots=shots,
            )
        )
    if rng.random() < 0.05:
        setups.append(SetupDraft(shot_setup_id=make_id(rng=rng), setup_name="To be planned", location_index=location_count - 1, shots=[]))
    return location_names, setups
