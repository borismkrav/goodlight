"""Lays a plan's setups and shots out on the Shoot Day chart.

The Shoot Day chart (the Timeline tab) owns all timing in the app: the shot list
holds no times. This module builds the blocks (entries) for one plan, following
the app's rules: a shot block is as long as the shot's duration, a setup block
spans exactly the shot blocks it holds, and a removed shot has no block. The
chart row of a block is not stored: the app draws a setup's blocks in the row of
the setup's location, and activities such as arrive, travel, break and pack up in
a row called Production.
"""

import random

from busy_photographer_records import (
    SetupDraft,
    ShootWindow,
    TimelineEntryDraft,
)
from busy_photographer_vocabulary import SHARED_ACTIVITY_TITLES, ShootTheme

ARRIVE_BEFORE_WINDOW_MINUTES = 30
PACK_UP_MINUTES = 20
BREAK_MINUTES = 30
WORK_MINUTES_BEFORE_BREAK = 300


def choose_scheduled_setups(*, rng: random.Random, setups: list[SetupDraft]) -> list[SetupDraft]:
    """Pick the setups that get blocks on the chart.

    A setup with no live shots has nothing to schedule. About one plan in twelve
    is only partly scheduled: its last setups stay off the chart, as when a
    photographer has not finished planning the day.

    Args:
        rng: The seeded random generator.
        setups: The plan's setups.

    Returns:
        The setups to place, in order.
    """
    setups_with_live_shots = [setup for setup in setups if any(shot.shot_status != "removed" for shot in setup.shots)]
    is_partly_scheduled = len(setups_with_live_shots) >= 2 and rng.random() < 0.08
    if is_partly_scheduled:
        return setups_with_live_shots[: rng.randint(a=1, b=len(setups_with_live_shots) - 1)]
    return setups_with_live_shots


def build_activity_entry(*, rng: random.Random, entry_kind: str, start_minute: int, duration_minutes: int) -> TimelineEntryDraft:
    """Build one activity block (arrive, lighting, travel, break or pack up) (the app shows it in the Production row).

    Args:
        rng: The seeded random generator.
        entry_kind: A key of `SHARED_ACTIVITY_TITLES`.
        start_minute: Start, in minutes after local midnight.
        duration_minutes: Length of the block.
    """
    return TimelineEntryDraft(
        entry_kind=entry_kind,
        title=rng.choice(seq=SHARED_ACTIVITY_TITLES[entry_kind]),
        start_minute_of_shoot_day=start_minute,
        end_minute_of_shoot_day=start_minute + duration_minutes,
        is_locked=rng.random() < 0.1,
        timeline_status="accepted",
    )


def build_setup_entries(*, rng: random.Random, setup: SetupDraft, setup_start_minute: int) -> list[TimelineEntryDraft]:
    """Build a setup's shot blocks back to back, then the setup block that spans them.

    The app keeps a setup block equal to the span of its shot blocks, so the
    setup's end is the end of its last shot block.

    Args:
        rng: The seeded random generator.
        setup: The setup to place.
        setup_start_minute: When the first shot starts.

    Returns:
        The shot blocks followed by the setup block.
    """
    timeline_status = "accepted" if rng.random() < 0.92 else "suggested"
    entries = []
    shot_start_minute = setup_start_minute
    for shot in setup.shots:
        if shot.shot_status == "removed":
            continue
        shot_end_minute = shot_start_minute + shot.duration_minutes
        entries.append(
            TimelineEntryDraft(
                entry_kind="shot",
                title=None,
                start_minute_of_shoot_day=shot_start_minute,
                end_minute_of_shoot_day=shot_end_minute,
                is_locked=False,
                timeline_status=timeline_status,
                shot_id=shot.shot_id,
            )
        )
        shot_start_minute = shot_end_minute
    entries.append(
        TimelineEntryDraft(
            entry_kind="shot_setup",
            title=None,
            start_minute_of_shoot_day=setup_start_minute,
            end_minute_of_shoot_day=shot_start_minute,
            is_locked=rng.random() < 0.05,
            timeline_status=timeline_status,
            shot_setup_id=setup.shot_setup_id,
        )
    )
    return entries


def build_timeline_entries(
    *, rng: random.Random, theme: ShootTheme, window: ShootWindow, setups: list[SetupDraft]
) -> list[TimelineEntryDraft]:
    """Lay the plan's setups and shots out on the Shoot Day chart.

    The day runs in order: arrive, build the lights (studio-style shoots only),
    then each setup with a move when the location changes and a break after
    about five hours of work, and finally pack up.

    Args:
        rng: The seeded random generator.
        theme: The kind of shoot.
        window: The booked window, which the day starts at.
        setups: The plan's setups.

    Returns:
        Chart blocks for every scheduled setup and activity.
    """
    scheduled_setups = choose_scheduled_setups(rng=rng, setups=setups)
    entries: list[TimelineEntryDraft] = []

    def add_activity(*, entry_kind: str, start_minute: int, duration_minutes: int) -> int:
        entries.append(
            build_activity_entry(
                rng=rng, entry_kind=entry_kind,
                start_minute=start_minute, duration_minutes=duration_minutes,
            )
        )
        return start_minute + duration_minutes

    add_activity(entry_kind="arrive", start_minute=window.start_minute - ARRIVE_BEFORE_WINDOW_MINUTES, duration_minutes=ARRIVE_BEFORE_WINDOW_MINUTES)
    cursor_minute = window.start_minute
    if theme.is_studio_style:
        cursor_minute = add_activity(entry_kind="lighting_setup", start_minute=cursor_minute, duration_minutes=rng.choice(seq=(30, 45, 60)))

    previous_location_index = None
    last_break_end_minute = cursor_minute
    for setup_index, setup in enumerate(scheduled_setups):
        has_moved_location = previous_location_index is not None and setup.location_index != previous_location_index
        if has_moved_location:
            cursor_minute = add_activity(entry_kind="travel", start_minute=cursor_minute, duration_minutes=rng.choice(seq=(15, 20, 30)))
        needs_break = setup_index > 0 and cursor_minute - last_break_end_minute >= WORK_MINUTES_BEFORE_BREAK
        if needs_break:
            cursor_minute = add_activity(entry_kind="break", start_minute=cursor_minute, duration_minutes=BREAK_MINUTES)
            last_break_end_minute = cursor_minute
        previous_location_index = setup.location_index

        setup_start_minute = cursor_minute + rng.choice(seq=(0, 0, 5, 5, 10, 15))
        setup_entries = build_setup_entries(rng=rng, setup=setup, setup_start_minute=setup_start_minute)
        entries.extend(setup_entries)
        cursor_minute = setup_entries[-1].end_minute_of_shoot_day

    if scheduled_setups:
        add_activity(entry_kind="packup", start_minute=cursor_minute, duration_minutes=PACK_UP_MINUTES)
    return entries
