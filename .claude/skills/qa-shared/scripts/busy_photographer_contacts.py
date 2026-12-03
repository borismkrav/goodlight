"""Invents the busy photographer's contact list and picks who is on each plan.

A contact is a person the photographer works with: a client, a model, an assistant. Every
contact gets a different name, and each plan gets a client plus a few crew members.
"""

import random

from busy_photographer_records import ChannelDraft, ParticipantDraft, make_id
from busy_photographer_vocabulary import (
    PARTICIPANT_FIRST_NAMES,
    PARTICIPANT_LAST_NAMES,
    SHARED_PARTICIPANT_NOTES,
    ShootTheme,
)


def build_contact_channels(*, rng: random.Random, first_name: str, last_name: str) -> list[ChannelDraft]:
    """Give one contact an email, and sometimes a phone number and an Instagram handle.

    The database requires emails in lowercase and phone numbers in the form
    `+` followed by digits, so the values are built to match.

    Args:
        rng: The seeded random generator.
        first_name: The contact's given name.
        last_name: The contact's family name.
    """
    channels = [ChannelDraft(channel_type="email", contact_address=f"{first_name}.{last_name}@example.com".lower())]
    if rng.random() < 0.7:
        phone_digits = "".join(str(rng.randint(a=0, b=9)) for _ in range(9))
        channels.append(ChannelDraft(channel_type="mobile", contact_address=f"+1{rng.randint(a=2, b=9)}{phone_digits}"))
    if rng.random() < 0.35:
        channels.append(ChannelDraft(channel_type="instagram", contact_address=f"{first_name}_{last_name}".lower()))
    return channels


def build_participant_roster(*, rng: random.Random, participant_count: int) -> list[ParticipantDraft]:
    """Invent the photographer's contact list, every contact with a different name.

    Names are drawn without replacement from every first-name and last-name
    pair, so no two contacts match. A few contacts are archived, and the number
    of ways to reach each one differs.

    Args:
        rng: The seeded random generator.
        participant_count: How many contacts to make.

    Returns:
        The contacts, in the order plans refer to them by index.
    """
    every_name_pair = [(first, last) for first in PARTICIPANT_FIRST_NAMES for last in PARTICIPANT_LAST_NAMES]
    chosen_name_pairs = rng.sample(population=every_name_pair, k=participant_count)
    roster = []
    for first_name, last_name in chosen_name_pairs:
        has_display_name = rng.random() < 0.25
        has_notes = rng.random() < 0.6
        roster.append(
            ParticipantDraft(
                participant_id=make_id(rng=rng),
                first_name=first_name,
                last_name=last_name,
                display_name=f"{first_name} {last_name[0]}." if has_display_name else None,
                notes_text=rng.choice(seq=SHARED_PARTICIPANT_NOTES) if has_notes else "",
                is_archived=rng.random() < 0.05,
                channels=build_contact_channels(rng=rng, first_name=first_name, last_name=last_name),
            )
        )
    return roster


def pick_participants_for_plan(*, rng: random.Random, theme: ShootTheme, roster: list[ParticipantDraft]) -> tuple[list[tuple[int, str]], str]:
    """Choose who is on a plan, and the client's name for the plan title.

    A client shoot always has one client plus up to five crew or family members.
    A personal project has up to two helpers and no client. Archived contacts
    are not added, because the app refuses to add an archived contact to a plan.

    Args:
        rng: The seeded random generator.
        theme: The kind of shoot.
        roster: Every contact.

    Returns:
        The (roster index, role) pairs, and the client's full name, or an empty
        string when the shoot has no client.
    """
    active_indexes = [index for index, contact in enumerate(roster) if not contact.is_archived]
    minimum_people = 1 if theme.has_client else 0
    maximum_people = 6 if theme.has_client else 2
    chosen_indexes = rng.sample(population=active_indexes, k=rng.randint(a=minimum_people, b=maximum_people))

    participant_roles: list[tuple[int, str]] = []
    client_name = ""
    for position, roster_index in enumerate(chosen_indexes):
        is_the_client = theme.has_client and position == 0
        if is_the_client:
            role = "Client"
            client_name = f"{roster[roster_index].first_name} {roster[roster_index].last_name}"
        else:
            role = rng.choice(seq=theme.roles[1:] if theme.has_client else theme.roles)
        participant_roles.append((roster_index, role))
    return participant_roles, client_name
